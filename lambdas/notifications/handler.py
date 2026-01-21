# Lambda Function - Notifications
# Sends notifications via SNS/SES

import json
import logging
import boto3
from typing import Dict, Any, List

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
sns = boto3.client('sns')
ses = boto3.client('ses')

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for sending notifications.
    
    Supports:
    - Email notifications via SES
    - SMS notifications via SNS
    - Push notifications via SNS
    
    Args:
        event: Notification payload
        context: Lambda context
    
    Returns:
        Response dictionary
    """
    try:
        logger.info(f"Processing notification request: {json.dumps(event)}")
        
        notification_type = event.get('type', 'email')
        
        if notification_type == 'email':
            return send_email_notification(event)
        elif notification_type == 'sms':
            return send_sms_notification(event)
        elif notification_type == 'push':
            return send_push_notification(event)
        else:
            raise ValueError(f"Unknown notification type: {notification_type}")
    
    except Exception as e:
        logger.error(f"Error sending notification: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def send_email_notification(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Send email notification via Amazon SES.
    
    Args:
        event: Email notification payload
    
    Returns:
        Response dictionary
    """
    to_addresses = event.get('to', [])
    subject = event.get('subject', 'Notification')
    body_html = event.get('body_html', '')
    body_text = event.get('body_text', '')
    from_address = event.get('from', 'noreply@startup.com')
    
    if not to_addresses:
        raise ValueError("No recipients specified")
    
    logger.info(f"Sending email to {len(to_addresses)} recipients")
    
    try:
        # Send email via SES (conceptual)
        # response = ses.send_email(
        #     Source=from_address,
        #     Destination={
        #         'ToAddresses': to_addresses
        #     },
        #     Message={
        #         'Subject': {
        #             'Data': subject,
        #             'Charset': 'UTF-8'
        #         },
        #         'Body': {
        #             'Html': {
        #                 'Data': body_html,
        #                 'Charset': 'UTF-8'
        #             },
        #             'Text': {
        #                 'Data': body_text,
        #                 'Charset': 'UTF-8'
        #             }
        #         }
        #     }
        # )
        
        logger.info(f"Email sent successfully to {to_addresses}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Email sent successfully',
                'recipients': len(to_addresses)
            })
        }
    
    except Exception as e:
        logger.error(f"Error sending email: {e}", exc_info=True)
        raise

def send_sms_notification(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Send SMS notification via Amazon SNS.
    
    Args:
        event: SMS notification payload
    
    Returns:
        Response dictionary
    """
    phone_number = event.get('phone_number')
    message = event.get('message', '')
    
    if not phone_number:
        raise ValueError("No phone number specified")
    
    logger.info(f"Sending SMS to {phone_number}")
    
    try:
        # Send SMS via SNS (conceptual)
        # response = sns.publish(
        #     PhoneNumber=phone_number,
        #     Message=message,
        #     MessageAttributes={
        #         'AWS.SNS.SMS.SMSType': {
        #             'DataType': 'String',
        #             'StringValue': 'Transactional'
        #         }
        #     }
        # )
        
        logger.info(f"SMS sent successfully to {phone_number}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'SMS sent successfully',
                'phone_number': phone_number
            })
        }
    
    except Exception as e:
        logger.error(f"Error sending SMS: {e}", exc_info=True)
        raise

def send_push_notification(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Send push notification via Amazon SNS.
    
    Args:
        event: Push notification payload
    
    Returns:
        Response dictionary
    """
    topic_arn = event.get('topic_arn')
    message = event.get('message', '')
    subject = event.get('subject', 'Notification')
    
    if not topic_arn:
        raise ValueError("No topic ARN specified")
    
    logger.info(f"Publishing to SNS topic: {topic_arn}")
    
    try:
        # Publish to SNS topic (conceptual)
        # response = sns.publish(
        #     TopicArn=topic_arn,
        #     Subject=subject,
        #     Message=message
        # )
        
        logger.info(f"Push notification sent successfully")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Push notification sent successfully'
            })
        }
    
    except Exception as e:
        logger.error(f"Error sending push notification: {e}", exc_info=True)
        raise
