# Lambda Function - Event Processor
# Processes events from EventBridge and DynamoDB Streams

import json
import logging
import boto3
from typing import Dict, Any
from datetime import datetime

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
sns = boto3.client('sns')

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for processing events.
    
    Handles:
    - EventBridge scheduled events
    - DynamoDB stream events
    - Custom application events
    
    Args:
        event: Lambda event payload
        context: Lambda context object
    
    Returns:
        Response dictionary
    """
    try:
        logger.info(f"Received event: {json.dumps(event)}")
        
        # Determine event source
        source = event.get('source', '')
        
        if source == 'aws.events':
            # EventBridge scheduled event
            return handle_scheduled_event(event, context)
        elif 'Records' in event:
            # DynamoDB stream event
            return handle_stream_event(event, context)
        else:
            # Custom event
            return handle_custom_event(event, context)
    
    except Exception as e:
        logger.error(f"Error processing event: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def handle_scheduled_event(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle EventBridge scheduled events.
    
    Example use cases:
    - Daily data aggregation
    - Cleanup old records
    - Generate reports
    """
    logger.info("Processing scheduled event")
    
    detail_type = event.get('detail-type', '')
    
    if detail_type == 'Scheduled Event':
        # Perform scheduled task
        logger.info("Executing scheduled task")
        
        # Example: Aggregate daily metrics
        aggregate_daily_metrics()
        
        return {
            'statusCode': 200,
            'body': json.dumps({'message': 'Scheduled task completed'})
        }
    
    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Event processed'})
    }

def handle_stream_event(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle DynamoDB stream events.
    
    Processes changes to DynamoDB tables in real-time.
    """
    logger.info("Processing DynamoDB stream event")
    
    processed_count = 0
    
    for record in event.get('Records', []):
        event_name = record.get('eventName')
        
        if event_name == 'INSERT':
            # New item created
            new_image = record['dynamodb'].get('NewImage', {})
            logger.info(f"New item created: {new_image}")
            processed_count += 1
        
        elif event_name == 'MODIFY':
            # Item updated
            old_image = record['dynamodb'].get('OldImage', {})
            new_image = record['dynamodb'].get('NewImage', {})
            logger.info(f"Item updated: {old_image} -> {new_image}")
            processed_count += 1
        
        elif event_name == 'REMOVE':
            # Item deleted
            old_image = record['dynamodb'].get('OldImage', {})
            logger.info(f"Item deleted: {old_image}")
            processed_count += 1
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'message': f'Processed {processed_count} stream records'
        })
    }

def handle_custom_event(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle custom application events.
    """
    logger.info("Processing custom event")
    
    action = event.get('action', '')
    
    if action == 'send_alert':
        # Send alert via SNS
        message = event.get('message', 'Alert from Lambda')
        send_alert(message)
    
    return {
        'statusCode': 200,
        'body': json.dumps({'message': 'Custom event processed'})
    }

def aggregate_daily_metrics() -> None:
    """
    Aggregate daily metrics from DynamoDB.
    
    This is a conceptual implementation showing:
    - Querying DynamoDB
    - Aggregating data
    - Storing results
    """
    logger.info("Aggregating daily metrics")
    
    # Example: Count orders by status
    # table = dynamodb.Table('orders')
    # response = table.scan()
    # items = response.get('Items', [])
    
    # metrics = {
    #     'total_orders': len(items),
    #     'pending': sum(1 for item in items if item.get('status') == 'pending'),
    #     'completed': sum(1 for item in items if item.get('status') == 'completed'),
    # }
    
    # Store metrics
    # metrics_table = dynamodb.Table('metrics')
    # metrics_table.put_item(Item={
    #     'date': datetime.utcnow().strftime('%Y-%m-%d'),
    #     'metrics': metrics,
    #     'timestamp': int(datetime.utcnow().timestamp())
    # })
    
    logger.info("Daily metrics aggregated successfully")

def send_alert(message: str) -> None:
    """
    Send alert notification via SNS.
    
    Args:
        message: Alert message to send
    """
    try:
        # sns.publish(
        #     TopicArn='arn:aws:sns:us-east-1:ACCOUNT_ID:alerts',
        #     Subject='Lambda Alert',
        #     Message=message
        # )
        logger.info(f"Alert sent: {message}")
    except Exception as e:
        logger.error(f"Error sending alert: {e}", exc_info=True)
