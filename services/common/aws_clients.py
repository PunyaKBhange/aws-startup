# AWS Clients
# Centralized AWS service client initialization

import boto3
from botocore.exceptions import ClientError
from functools import lru_cache
import logging
from typing import Optional, Dict, Any

from services.common.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

@lru_cache()
def get_dynamodb_resource():
    """Get cached DynamoDB resource"""
    return boto3.resource('dynamodb', region_name=settings.aws_region)

@lru_cache()
def get_s3_client():
    """Get cached S3 client"""
    return boto3.client('s3', region_name=settings.aws_region)

@lru_cache()
def get_sqs_client():
    """Get cached SQS client"""
    return boto3.client('sqs', region_name=settings.aws_region)

@lru_cache()
def get_sns_client():
    """Get cached SNS client"""
    return boto3.client('sns', region_name=settings.aws_region)

@lru_cache()
def get_secrets_manager_client():
    """Get cached Secrets Manager client"""
    return boto3.client('secretsmanager', region_name=settings.aws_region)

def get_dynamodb_table(table_type: str):
    """
    Get DynamoDB table by type.
    
    Args:
        table_type: Type of table (users, sessions, orders)
    
    Returns:
        DynamoDB Table resource
    """
    dynamodb = get_dynamodb_resource()
    
    table_names = {
        "users": settings.dynamodb_users_table,
        "sessions": settings.dynamodb_sessions_table,
        "orders": settings.dynamodb_orders_table,
    }
    
    table_name = table_names.get(table_type)
    if not table_name:
        raise ValueError(f"Unknown table type: {table_type}")
    
    return dynamodb.Table(table_name)

def publish_to_sqs(queue_name: str, message: Dict[str, Any]) -> Optional[str]:
    """
    Publish message to SQS queue.
    
    Args:
        queue_name: Name of the SQS queue
        message: Message body (will be JSON serialized)
    
    Returns:
        Message ID if successful, None otherwise
    """
    try:
        sqs = get_sqs_client()
        
        # Get queue URL
        response = sqs.get_queue_url(QueueName=queue_name)
        queue_url = response['QueueUrl']
        
        # Send message
        import json
        response = sqs.send_message(
            QueueUrl=queue_url,
            MessageBody=json.dumps(message)
        )
        
        logger.info(f"Published message to SQS queue: {queue_name}")
        return response['MessageId']
    
    except ClientError as e:
        logger.error(f"Error publishing to SQS: {e}", exc_info=True)
        return None

def publish_to_sns(topic_name: str, message: str, subject: Optional[str] = None) -> Optional[str]:
    """
    Publish message to SNS topic.
    
    Args:
        topic_name: Name of the SNS topic
        message: Message to publish
        subject: Optional subject line
    
    Returns:
        Message ID if successful, None otherwise
    """
    try:
        sns = get_sns_client()
        
        # Construct topic ARN
        topic_arn = f"arn:aws:sns:{settings.aws_region}:ACCOUNT_ID:{topic_name}"
        
        # Publish message
        kwargs = {
            "TopicArn": topic_arn,
            "Message": message,
        }
        if subject:
            kwargs["Subject"] = subject
        
        response = sns.publish(**kwargs)
        
        logger.info(f"Published message to SNS topic: {topic_name}")
        return response['MessageId']
    
    except ClientError as e:
        logger.error(f"Error publishing to SNS: {e}", exc_info=True)
        return None

def upload_to_s3(bucket_name: str, key: str, data: bytes, metadata: Optional[Dict[str, str]] = None) -> bool:
    """
    Upload data to S3 bucket.
    
    Args:
        bucket_name: Name of the S3 bucket
        key: Object key (path)
        data: Data to upload
        metadata: Optional metadata
    
    Returns:
        True if successful, False otherwise
    """
    try:
        s3 = get_s3_client()
        
        kwargs = {
            "Bucket": bucket_name,
            "Key": key,
            "Body": data,
            "ServerSideEncryption": "AES256",
        }
        if metadata:
            kwargs["Metadata"] = metadata
        
        s3.put_object(**kwargs)
        
        logger.info(f"Uploaded object to S3: s3://{bucket_name}/{key}")
        return True
    
    except ClientError as e:
        logger.error(f"Error uploading to S3: {e}", exc_info=True)
        return False

def get_secret(secret_name: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve secret from AWS Secrets Manager.
    
    Args:
        secret_name: Name of the secret
    
    Returns:
        Secret value as dictionary, None if error
    """
    try:
        client = get_secrets_manager_client()
        
        response = client.get_secret_value(SecretId=secret_name)
        
        import json
        return json.loads(response['SecretString'])
    
    except ClientError as e:
        logger.error(f"Error retrieving secret: {e}", exc_info=True)
        return None
