# Event Processor Lambda Function

## Purpose

Processes events from various sources:
- EventBridge scheduled events (cron jobs)
- DynamoDB Streams (real-time data changes)
- Custom application events

## Triggers

- **EventBridge Rule**: Daily at 2 AM UTC for metric aggregation
- **DynamoDB Stream**: Orders table changes
- **Manual Invocation**: Custom events via API or CLI

## Environment Variables

- `ENVIRONMENT`: Environment name (dev/prod)
- `LOG_LEVEL`: Logging level (INFO/DEBUG)
- `METRICS_TABLE`: DynamoDB table for storing metrics
- `ALERTS_TOPIC_ARN`: SNS topic ARN for alerts

## IAM Permissions Required

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:Query",
        "dynamodb:Scan"
      ],
      "Resource": "arn:aws:dynamodb:*:*:table/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:*:*:*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

## Deployment

```bash
# Package Lambda function
cd lambdas/event_processor
pip install -r requirements.txt -t .
zip -r function.zip .

# Deploy via AWS CLI (conceptual)
aws lambda update-function-code \
  --function-name event-processor \
  --zip-file fileb://function.zip
```

## Monitoring

- CloudWatch Logs: `/aws/lambda/event-processor`
- CloudWatch Metrics: Invocations, Errors, Duration
- X-Ray Tracing: Enabled for distributed tracing
