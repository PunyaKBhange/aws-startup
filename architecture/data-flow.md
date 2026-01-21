# Data Flow Architecture

## 🔄 Overview

This document illustrates how data flows through the AWS startup platform, from user requests to database persistence, including synchronous API calls, asynchronous job processing, and event-driven workflows.

## 📊 Data Flow Patterns

### 1. Synchronous API Request Flow

```
┌─────────┐
│  User   │
└────┬────┘
     │ HTTPS Request
     │ POST /api/orders
     ▼
┌─────────────────────┐
│   CloudFront CDN    │ ← Cache Layer (Static Content)
└────┬────────────────┘
     │ Cache Miss
     ▼
┌─────────────────────┐
│  Application LB     │ ← SSL Termination, Routing
│  (Multi-AZ)         │
└────┬────────────────┘
     │ HTTP (Internal)
     ▼
┌─────────────────────┐
│  ECS Fargate Task   │
│  (API Service)      │
│                     │
│  1. Validate Input  │ ← Pydantic Schema
│  2. Check Auth      │ ← JWT Token Validation
│  3. Business Logic  │
│  4. Database Write  │
│  5. Queue Job       │
│  6. Return Response │
└────┬────┬───────┬───┘
     │    │       │
     │    │       └──────────────┐
     │    │                      │
     ▼    ▼                      ▼
┌─────┐ ┌──────────┐      ┌──────────┐
│ RDS │ │ DynamoDB │      │   SQS    │
│     │ │          │      │  Queue   │
│ ✓   │ │    ✓     │      │    ✓     │
└─────┘ └──────────┘      └──────────┘
     │
     │ Response
     ▼
┌─────────┐
│  User   │ ← JSON Response (201 Created)
└─────────┘
```

**Step-by-Step Flow**:

1. **User Request**: POST /api/orders with order data
2. **CloudFront**: Checks cache (miss for POST), forwards to ALB
3. **ALB**: SSL termination, health check, routes to healthy ECS task
4. **API Service**:
   - Validates request body against Pydantic schema
   - Verifies JWT token, extracts user_id
   - Creates order record in RDS (PostgreSQL)
   - Updates user session in DynamoDB
   - Publishes message to SQS for email notification
   - Returns 201 Created with order_id
5. **Response**: Flows back through ALB → CloudFront → User

**Latency Breakdown**:
- CloudFront → ALB: 10-20ms
- ALB → ECS: 5-10ms
- API Processing: 50-100ms
- RDS Write: 10-20ms
- DynamoDB Write: 5-10ms
- **Total: ~100-160ms**

### 2. Asynchronous Job Processing Flow

```
┌──────────────────┐
│   API Service    │
│  (ECS Fargate)   │
└────────┬─────────┘
         │ Publish Message
         │ {"order_id": 123, "action": "send_confirmation"}
         ▼
    ┌─────────┐
    │   SQS   │ ← Message Queue (Decoupling)
    │  Queue  │
    └────┬────┘
         │ Poll (Long Polling)
         │ ReceiveMessage API
         ▼
┌──────────────────┐
│  Worker Service  │
│  (ECS Fargate)   │
│                  │
│  1. Receive Msg  │
│  2. Process Job  │
│  3. Update DB    │
│  4. Delete Msg   │
└────┬─────┬───────┘
     │     │
     │     └─────────────┐
     ▼                   ▼
┌─────────┐         ┌─────────┐
│   RDS   │         │   SNS   │
│ (Update)│         │ (Notify)│
└─────────┘         └────┬────┘
                         │ Fan-out
                         ▼
                    ┌─────────┐
                    │ Lambda  │ ← Send Email via SES
                    └─────────┘
```

**Step-by-Step Flow**:

1. **API Service**: Publishes message to SQS queue
2. **SQS Queue**: Stores message durably (14-day retention)
3. **Worker Service**: 
   - Long-polls SQS (20-second wait)
   - Receives message batch (up to 10 messages)
   - Processes each message:
     - Fetch order details from RDS
     - Generate confirmation email
     - Update order status to "confirmed"
     - Publish to SNS topic
   - Deletes message from queue (acknowledges completion)
4. **SNS Topic**: Fans out to subscribers
5. **Lambda Function**: Sends email via Amazon SES

**Reliability Features**:
- **Visibility Timeout**: 30 seconds (prevents duplicate processing)
- **Dead Letter Queue**: Failed messages after 3 retries
- **Idempotency**: Worker checks order status before processing

### 3. Event-Driven Serverless Flow

```
┌──────────────────┐
│  EventBridge     │ ← Scheduled Rule (cron)
│  (Event Bus)     │    "Every day at 2 AM UTC"
└────────┬─────────┘
         │ Trigger Event
         │ {"source": "scheduled", "action": "daily_sync"}
         ▼
    ┌─────────────┐
    │   Lambda    │
    │ (Data Sync) │
    │             │
    │ 1. Read S3  │ ──────┐
    │ 2. Process  │       │
    │ 3. Write DB │       │
    │ 4. Log      │       │
    └────┬────────┘       │
         │                │
         │                ▼
         │           ┌─────────┐
         │           │   S3    │ ← Raw Data Files
         │           │ Bucket  │
         │           └─────────┘
         │
         ├───────────────┐
         │               │
         ▼               ▼
    ┌─────────┐    ┌──────────┐
    │DynamoDB │    │CloudWatch│
    │ (Write) │    │   Logs   │
    └─────────┘    └──────────┘
```

**Step-by-Step Flow**:

1. **EventBridge Rule**: Triggers at scheduled time
2. **Lambda Function**:
   - Reads CSV files from S3 (daily exports)
   - Parses and validates data
   - Batch writes to DynamoDB (25 items per batch)
   - Logs progress to CloudWatch
3. **Error Handling**:
   - Lambda retries failed batches (2 attempts)
   - Sends alert to SNS if critical failure
   - Stores failed records in DLQ

### 4. Real-Time Data Streaming Flow

```
┌──────────────────┐
│   API Service    │
└────────┬─────────┘
         │ Write Item
         ▼
    ┌──────────┐
    │ DynamoDB │ ← Streams Enabled
    │  Table   │
    └────┬─────┘
         │ Stream Record
         │ {"eventName": "INSERT", "newImage": {...}}
         ▼
    ┌──────────────┐
    │ DynamoDB     │
    │ Stream       │
    └────┬─────────┘
         │ Trigger
         ▼
    ┌──────────────┐
    │   Lambda     │
    │ (Processor)  │
    │              │
    │ 1. Aggregate │
    │ 2. Analyze   │
    │ 3. Alert     │
    └────┬─────────┘
         │
         ├──────────────┐
         │              │
         ▼              ▼
    ┌────────┐    ┌─────────┐
    │   S3   │    │   SNS   │
    │(Archive)│    │ (Alert) │
    └────────┘    └─────────┘
```

**Use Cases**:
- Real-time analytics
- Audit logging
- Data replication
- Alerting on specific events

### 5. File Upload & Processing Flow

```
┌─────────┐
│  User   │
└────┬────┘
     │ Upload File
     │ POST /api/upload
     ▼
┌──────────────┐
│ API Service  │
│              │
│ 1. Validate  │
│ 2. Get S3    │
│    Presigned │
│    URL       │
│ 3. Return    │
│    URL       │
└────┬─────────┘
     │ Presigned URL
     ▼
┌─────────┐
│  User   │
└────┬────┘
     │ Direct Upload (HTTPS)
     ▼
┌──────────────┐
│   S3 Bucket  │ ← Server-Side Encryption
│  (Uploads)   │
└────┬─────────┘
     │ S3 Event Notification
     ▼
┌──────────────┐
│   Lambda     │
│ (Processor)  │
│              │
│ 1. Validate  │
│ 2. Scan      │ ← Virus Scan
│ 3. Transform │ ← Resize Image
│ 4. Store     │
└────┬─────────┘
     │
     ├──────────────┐
     │              │
     ▼              ▼
┌─────────┐    ┌─────────┐
│   S3    │    │   RDS   │
│(Processed)│   │(Metadata)│
└─────────┘    └─────────┘
```

**Security Features**:
- Presigned URLs (time-limited, 15 minutes)
- Direct upload to S3 (no API server load)
- Virus scanning (ClamAV in Lambda)
- Metadata validation

## 🔐 Data Security in Transit

### Encryption Layers

```
User Browser
    │ TLS 1.3
    ▼
CloudFront (SSL Termination)
    │ TLS 1.2
    ▼
Application Load Balancer (SSL Termination)
    │ HTTP (Internal VPC)
    ▼
ECS Fargate Task
    │ HTTPS (AWS SDK)
    ▼
RDS / DynamoDB / S3
    │ Encrypted at Rest (KMS)
```

### Data Classification

| Data Type | Storage | Encryption | Retention |
|-----------|---------|------------|-----------|
| User Credentials | Secrets Manager | KMS | Indefinite |
| PII (Email, Name) | RDS | KMS | 7 years |
| Session Tokens | DynamoDB | AWS-Managed | 24 hours |
| Application Logs | CloudWatch → S3 | SSE-S3 | 90 days |
| User Uploads | S3 | KMS | 1 year |
| Database Backups | RDS Snapshots | KMS | 7 days |

## 📊 Data Consistency Patterns

### Strong Consistency (RDS)

```python
# services/api/routes/orders.py
from sqlalchemy.orm import Session
from services.api.models.order import Order

def create_order(db: Session, user_id: int, items: list):
    # ACID transaction
    order = Order(user_id=user_id, status="pending")
    db.add(order)
    
    for item in items:
        order_item = OrderItem(order=order, **item)
        db.add(order_item)
    
    db.commit()  # All or nothing
    db.refresh(order)
    return order
```

### Eventual Consistency (DynamoDB)

```python
# services/common/aws_clients.py
import boto3

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('user_sessions')

# Write
table.put_item(Item={'user_id': '123', 'session_token': 'abc'})

# Read (eventually consistent by default)
response = table.get_item(Key={'user_id': '123'})

# Read (strongly consistent if needed)
response = table.get_item(
    Key={'user_id': '123'},
    ConsistentRead=True  # Higher cost, lower latency
)
```

## 🔄 Data Replication

### RDS Multi-AZ (Synchronous)

```
┌──────────────────┐
│  Primary (AZ-A)  │
│  RDS Instance    │
└────────┬─────────┘
         │ Synchronous Replication
         │ (Every Write)
         ▼
┌──────────────────┐
│ Standby (AZ-B)   │
│  RDS Instance    │
└──────────────────┘

Failover: Automatic (60-120 seconds)
RPO: 0 (no data loss)
RTO: 1-2 minutes
```

### RDS Read Replica (Asynchronous)

```
┌──────────────────┐
│  Primary         │
│  RDS Instance    │
└────────┬─────────┘
         │ Asynchronous Replication
         │ (Seconds lag)
         ▼
┌──────────────────┐
│  Read Replica    │
│  (Read-Only)     │
└──────────────────┘

Use Case: Scale read-heavy workloads
Lag: Typically < 1 second
```

### S3 Cross-Region Replication

```hcl
resource "aws_s3_bucket_replication_configuration" "replication" {
  bucket = aws_s3_bucket.source.id
  role   = aws_iam_role.replication.arn

  rule {
    id     = "replicate-all"
    status = "Enabled"

    destination {
      bucket        = aws_s3_bucket.destination.arn
      storage_class = "STANDARD_IA"
      
      replication_time {
        status = "Enabled"
        time {
          minutes = 15  # 99.99% within 15 minutes
        }
      }
    }
  }
}
```

## 📈 Data Access Patterns

### Read-Heavy Pattern (Caching)

```
User Request
    │
    ▼
┌─────────────┐
│ CloudFront  │ ← Edge Cache (TTL: 1 hour)
└──────┬──────┘
       │ Cache Miss
       ▼
┌─────────────┐
│ API Service │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ ElastiCache │ ← In-Memory Cache (TTL: 5 min)
│   (Redis)   │
└──────┬──────┘
       │ Cache Miss
       ▼
┌─────────────┐
│     RDS     │ ← Source of Truth
│ (Read Replica)
└─────────────┘
```

### Write-Heavy Pattern (Buffering)

```
API Service
    │
    ▼
┌─────────────┐
│ Kinesis     │ ← Stream Buffer
│ Data Stream │
└──────┬──────┘
       │ Batch (1000 records)
       ▼
┌─────────────┐
│   Lambda    │ ← Process & Aggregate
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  DynamoDB   │ ← Batch Write
└─────────────┘
```

## 🎯 Key Takeaways

✅ **Synchronous Flows**: Use for user-facing operations (< 200ms)  
✅ **Asynchronous Flows**: Use for background jobs, email, reporting  
✅ **Event-Driven**: Use for decoupled, scalable architectures  
✅ **Caching**: Reduce database load, improve latency  
✅ **Encryption**: Protect data at rest and in transit  
✅ **Replication**: Ensure high availability and disaster recovery  

## 📚 References

- [AWS Data Transfer Pricing](https://aws.amazon.com/ec2/pricing/on-demand/#Data_Transfer)
- [DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html)
- [S3 Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/NotificationHowTo.html)
