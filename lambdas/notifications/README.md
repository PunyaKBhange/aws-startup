# Notifications Lambda Function

## Purpose

Centralized notification service for sending:
- Email notifications via Amazon SES
- SMS notifications via Amazon SNS
- Push notifications via SNS topics

## Event Payload Examples

### Email Notification
```json
{
  "type": "email",
  "to": ["user@example.com"],
  "subject": "Order Confirmation",
  "body_html": "<h1>Thank you for your order!</h1>",
  "body_text": "Thank you for your order!",
  "from": "noreply@startup.com"
}
```

### SMS Notification
```json
{
  "type": "sms",
  "phone_number": "+1234567890",
  "message": "Your verification code is: 123456"
}
```

### Push Notification
```json
{
  "type": "push",
  "topic_arn": "arn:aws:sns:us-east-1:ACCOUNT_ID:user-notifications",
  "subject": "New Message",
  "message": "You have a new message!"
}
```

## Environment Variables

- `ENVIRONMENT`: Environment name
- `FROM_EMAIL`: Default sender email address
- `SES_CONFIGURATION_SET`: SES configuration set name

## IAM Permissions

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ses:SendEmail",
        "ses:SendRawEmail"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "*"
    }
  ]
}
```
