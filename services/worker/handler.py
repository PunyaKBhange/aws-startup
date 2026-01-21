# Worker Service - Background Job Processor
# Processes async jobs from SQS queues

import logging
import time
import json
import signal
import sys
from typing import Dict, Any

from services.common.config import get_settings
from services.common.logging import setup_logging
from services.common.aws_clients import get_sqs_client, get_dynamodb_table, publish_to_sns
from services.worker.tasks import email, data_processing

# Initialize settings and logging
settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

# Graceful shutdown flag
shutdown_requested = False

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    global shutdown_requested
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    shutdown_requested = True

# Register signal handlers
signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

def process_message(message: Dict[str, Any]) -> bool:
    """
    Process a single SQS message.
    
    Args:
        message: SQS message dictionary
    
    Returns:
        True if processing succeeded, False otherwise
    """
    try:
        # Parse message body
        body = json.loads(message['Body'])
        action = body.get('action')
        
        logger.info(f"Processing message: {action}")
        
        # Route to appropriate task handler
        if action == 'send_email':
            return email.send_confirmation_email(body)
        elif action == 'process_order':
            return data_processing.process_order(body)
        elif action == 'generate_report':
            return data_processing.generate_report(body)
        else:
            logger.warning(f"Unknown action: {action}")
            return False
    
    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)
        return False

def poll_queue(queue_url: str, max_messages: int = 10, wait_time: int = 20):
    """
    Poll SQS queue for messages.
    
    Args:
        queue_url: SQS queue URL
        max_messages: Maximum messages to receive per poll
        wait_time: Long polling wait time in seconds
    """
    sqs = get_sqs_client()
    
    while not shutdown_requested:
        try:
            # Receive messages from queue (long polling)
            response = sqs.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=max_messages,
                WaitTimeSeconds=wait_time,
                VisibilityTimeout=30,
                MessageAttributeNames=['All']
            )
            
            messages = response.get('Messages', [])
            
            if not messages:
                logger.debug("No messages received, continuing to poll...")
                continue
            
            logger.info(f"Received {len(messages)} messages from queue")
            
            # Process each message
            for message in messages:
                if shutdown_requested:
                    logger.info("Shutdown requested, stopping message processing")
                    break
                
                # Process message
                success = process_message(message)
                
                if success:
                    # Delete message from queue
                    sqs.delete_message(
                        QueueUrl=queue_url,
                        ReceiptHandle=message['ReceiptHandle']
                    )
                    logger.info(f"Successfully processed and deleted message")
                else:
                    # Message will become visible again after visibility timeout
                    logger.warning(f"Message processing failed, will retry")
        
        except Exception as e:
            logger.error(f"Error polling queue: {e}", exc_info=True)
            time.sleep(5)  # Back off on error

def main():
    """Main worker entry point"""
    logger.info(f"Starting worker service in {settings.environment} environment")
    logger.info(f"Queue: {settings.sqs_background_jobs_queue}")
    
    try:
        # Get queue URL
        sqs = get_sqs_client()
        response = sqs.get_queue_url(QueueName=settings.sqs_background_jobs_queue)
        queue_url = response['QueueUrl']
        
        logger.info(f"Connected to queue: {queue_url}")
        
        # Start polling
        poll_queue(queue_url)
    
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Fatal error in worker: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Worker service shutting down")

if __name__ == "__main__":
    main()
