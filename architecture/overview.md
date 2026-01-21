# Architecture Overview

## 🎯 Purpose

This document provides a comprehensive overview of the conceptual AWS cloud platform architecture designed for a modern SaaS startup. The architecture demonstrates production-grade patterns for scalability, reliability, security, and cost optimization.

## 🏗️ High-Level Architecture

### System Context

```
┌──────────────────────────────────────────────────────────────────┐
│                         AWS Cloud (us-east-1)                     │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │                    VPC (10.0.0.0/16)                        │  │
│  │                                                              │  │
│  │  ┌─────────────────────────────────────────────────────┐   │  │
│  │  │          Availability Zone A (us-east-1a)           │   │  │
│  │  │                                                      │   │  │
│  │  │  Public Subnet (10.0.1.0/24)                        │   │  │
│  │  │  ┌──────────────────────────┐                       │   │  │
│  │  │  │    ALB (Primary)         │                       │   │  │
│  │  │  └──────────────────────────┘                       │   │  │
│  │  │                                                      │   │  │
│  │  │  Private Subnet (10.0.10.0/24)                      │   │  │
│  │  │  ┌──────────────┐  ┌──────────────┐                │   │  │
│  │  │  │ ECS Task     │  │ RDS Primary  │                │   │  │
│  │  │  │ (API)        │  │ (PostgreSQL) │                │   │  │
│  │  │  └──────────────┘  └──────────────┘                │   │  │
│  │  └─────────────────────────────────────────────────────┘   │  │
│  │                                                              │  │
│  │  ┌─────────────────────────────────────────────────────┐   │  │
│  │  │          Availability Zone B (us-east-1b)           │   │  │
│  │  │                                                      │   │  │
│  │  │  Public Subnet (10.0.2.0/24)                        │   │  │
│  │  │  ┌──────────────────────────┐                       │   │  │
│  │  │  │    ALB (Secondary)       │                       │   │  │
│  │  │  └──────────────────────────┘                       │   │  │
│  │  │                                                      │   │  │
│  │  │  Private Subnet (10.0.11.0/24)                      │   │  │
│  │  │  ┌──────────────┐  ┌──────────────┐                │   │  │
│  │  │  │ ECS Task     │  │ RDS Standby  │                │   │  │
│  │  │  │ (Worker)     │  │ (Replica)    │                │   │  │
│  │  │  └──────────────┘  └──────────────┘                │   │  │
│  │  └─────────────────────────────────────────────────────┘   │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │                   Regional Services                         │  │
│  │                                                              │  │
│  │  DynamoDB │ S3 │ Lambda │ API Gateway │ CloudWatch │ KMS   │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

## 🔄 Request Flow

### 1. User API Request Flow

```
User → Route53 → CloudFront (CDN) → ALB → ECS (API Service) → RDS/DynamoDB → Response
                                      │
                                      └──→ S3 (for file uploads)
```

**Step-by-step:**
1. User makes HTTPS request to `api.startup.com`
2. Route53 resolves DNS to CloudFront distribution
3. CloudFront caches static responses, forwards dynamic to ALB
4. ALB performs SSL termination and routes to healthy ECS task
5. ECS Fargate task (FastAPI) processes request
6. Application queries RDS (relational data) or DynamoDB (sessions)
7. Response flows back through ALB → CloudFront → User

### 2. Background Job Processing Flow

```
API Service → SQS Queue → ECS Worker Service → Process → Update DB → SNS Notification
```

**Step-by-step:**
1. API service receives request requiring async processing
2. Message published to SQS queue
3. Worker service polls SQS for messages
4. Worker processes job (data transformation, email sending, etc.)
5. Updates database with results
6. Publishes completion notification to SNS
7. Lambda function sends user notification

### 3. Event-Driven Serverless Flow

```
EventBridge Rule → Lambda Function → DynamoDB/S3 → CloudWatch Logs
```

**Step-by-step:**
1. Scheduled EventBridge rule triggers (e.g., daily at midnight)
2. Lambda function executes data sync operation
3. Reads from S3, processes, writes to DynamoDB
4. Logs execution to CloudWatch
5. CloudWatch alarm triggers if errors exceed threshold

## 🧩 Component Responsibilities

### Networking Layer (VPC)

**Purpose**: Isolated network environment with public/private segmentation

**Components**:
- **VPC**: Logical isolation boundary (10.0.0.0/16)
- **Public Subnets**: Internet-facing resources (ALB, NAT Gateway)
- **Private Subnets**: Protected resources (ECS, RDS, Lambda)
- **Internet Gateway**: Public internet access
- **NAT Gateway**: Outbound internet for private subnets
- **Route Tables**: Traffic routing rules

**Design Decisions**:
- Multi-AZ deployment for high availability
- /24 subnets provide 251 usable IPs each
- Separate subnets for different resource types (future expansion)

### Compute Layer (ECS Fargate)

**Purpose**: Run containerized microservices without managing servers

**Services**:
1. **API Service**
   - FastAPI application
   - Handles REST API requests
   - Auto-scales 2-10 tasks based on CPU
   - 0.5 vCPU, 1GB RAM per task

2. **Worker Service**
   - Background job processor
   - Polls SQS queues
   - Runs data processing tasks
   - 0.5 vCPU, 1GB RAM per task

**Design Decisions**:
- Fargate over EC2: No server management, pay-per-use
- Task-level IAM roles: Least privilege security
- Service discovery: Internal DNS for service-to-service calls

### Load Balancing (ALB)

**Purpose**: Distribute traffic across healthy ECS tasks

**Features**:
- Internet-facing, multi-AZ
- Path-based routing (/api/*, /health)
- SSL/TLS termination (ACM certificate)
- Health checks every 30 seconds
- Connection draining for graceful shutdowns

**Design Decisions**:
- ALB over NLB: HTTP/HTTPS routing, WebSocket support
- Sticky sessions for stateful operations
- Access logs to S3 for auditing

### Data Layer

#### RDS PostgreSQL

**Purpose**: Persistent relational data storage

**Configuration**:
- Multi-AZ deployment (automatic failover)
- db.t3.medium (2 vCPU, 4GB RAM)
- 100GB GP3 storage (auto-scaling to 500GB)
- Automated backups (7-day retention)
- Encryption at rest (KMS)

**Use Cases**:
- User accounts and profiles
- Order transactions
- Product catalog
- Audit logs

#### DynamoDB

**Purpose**: High-performance NoSQL for low-latency access

**Configuration**:
- On-demand billing mode
- Point-in-time recovery enabled
- Global secondary indexes for query patterns
- Encryption at rest (AWS-managed keys)

**Use Cases**:
- User sessions
- Real-time analytics
- Feature flags
- Cache layer

#### S3

**Purpose**: Object storage for files and backups

**Buckets**:
1. **Application Bucket**: User uploads, processed files
2. **Logs Bucket**: ALB logs, application logs
3. **Backups Bucket**: Database snapshots, disaster recovery

**Features**:
- Versioning enabled
- Lifecycle policies (Glacier after 90 days)
- Server-side encryption (SSE-S3)
- Cross-region replication (conceptual for prod)

### Serverless Layer

#### Lambda Functions

**Purpose**: Event-driven, serverless compute

**Functions**:
1. **Event Processor**: Handles EventBridge events
2. **Notification Service**: Sends emails/SMS via SNS
3. **Data Sync**: Periodic data synchronization

**Configuration**:
- Python 3.11 runtime
- 512MB memory allocation
- 30-second timeout
- VPC integration for RDS access

#### API Gateway

**Purpose**: Managed REST API for serverless endpoints

**Features**:
- Request validation
- Rate limiting (10,000 req/sec)
- API key management
- CORS configuration

### Observability Layer (CloudWatch)

**Purpose**: Centralized logging, monitoring, and alerting

**Components**:
1. **Log Groups**: Per-service log aggregation
2. **Metrics**: CPU, memory, request count, error rate
3. **Alarms**: Automated alerts for threshold breaches
4. **Dashboards**: Real-time operational visibility

**Key Metrics**:
- ECS CPU/Memory utilization
- ALB request count, latency, 5xx errors
- RDS connections, storage, IOPS
- Lambda invocations, errors, duration

## 🔐 Security Architecture

### Defense in Depth

**Layer 1: Network**
- VPC isolation
- Private subnets for compute/data
- Security groups (stateful firewall)
- NACLs (stateless firewall)

**Layer 2: Identity**
- IAM roles (no long-lived credentials)
- Least privilege policies
- MFA for human access
- Service-linked roles

**Layer 3: Data**
- Encryption at rest (KMS)
- Encryption in transit (TLS 1.2+)
- Secrets Manager for credentials
- S3 bucket policies

**Layer 4: Application**
- Input validation (Pydantic)
- SQL injection prevention (ORM)
- CORS restrictions
- Rate limiting

**Layer 5: Monitoring**
- CloudTrail (API audit logs)
- GuardDuty (threat detection)
- Security Hub (compliance)
- CloudWatch alarms

## 📊 Scalability Strategy

### Horizontal Scaling

**ECS Services**:
- Target tracking: 70% CPU utilization
- Min: 2 tasks, Max: 10 tasks
- Scale-out: Add task in 60 seconds
- Scale-in: Remove task in 300 seconds

**RDS**:
- Read replicas for read-heavy workloads
- Connection pooling (PgBouncer)

**DynamoDB**:
- On-demand mode auto-scales
- Partition key design prevents hot partitions

### Vertical Scaling

**ECS Tasks**: Increase vCPU/memory allocation
**RDS**: Upgrade instance class (db.t3.medium → db.r6g.large)
**Lambda**: Increase memory (scales CPU proportionally)

## 🔄 High Availability

### Multi-AZ Deployment

- **ALB**: Deployed in 2 AZs
- **ECS**: Tasks distributed across AZs
- **RDS**: Synchronous replication to standby
- **NAT Gateway**: One per AZ for redundancy

### Failure Scenarios

| Component | Failure | Recovery |
|-----------|---------|----------|
| ECS Task | Crashes | ECS launches new task in 30s |
| AZ Outage | Zone down | Traffic routes to healthy AZ |
| RDS Primary | Database failure | Automatic failover to standby (60-120s) |
| ALB | Load balancer issue | Route53 health check fails over |

### Recovery Time Objectives (RTO)

- **ECS Task Failure**: < 1 minute
- **AZ Failure**: < 2 minutes
- **RDS Failover**: < 2 minutes
- **Full Region Failure**: Manual failover (conceptual)

## 💰 Cost Optimization

### Cost Breakdown (Monthly - Dev Environment)

| Service | Cost | Justification |
|---------|------|---------------|
| ECS Fargate | $50 | 2 tasks × 0.5 vCPU × 1GB × 730 hrs |
| RDS (db.t3.medium) | $60 | Single-AZ for dev |
| ALB | $20 | Fixed cost + data processing |
| NAT Gateway | $35 | Data transfer costs |
| S3 | $5 | 100GB storage |
| DynamoDB | $10 | On-demand, low traffic |
| Lambda | $2 | Free tier covers most |
| CloudWatch | $10 | Logs and metrics |
| **Total** | **~$192** | |

### Optimization Strategies

1. **Auto-Scaling**: Scale down during off-peak hours
2. **Reserved Instances**: RDS 1-year commitment (40% savings)
3. **S3 Lifecycle**: Move to Glacier after 90 days
4. **CloudWatch Logs**: 7-day retention for dev
5. **Spot Instances**: For non-critical batch jobs (conceptual)

## 🎓 Key Takeaways

This architecture demonstrates:

✅ **Scalability**: Auto-scaling at compute and data layers  
✅ **Reliability**: Multi-AZ, automated failover  
✅ **Security**: Defense-in-depth, encryption everywhere  
✅ **Cost-Efficiency**: Right-sized resources, lifecycle policies  
✅ **Observability**: Comprehensive logging and monitoring  
✅ **Maintainability**: IaC, modular design, clear separation of concerns  

## 📚 References

- [AWS Well-Architected Framework](https://aws.amazon.com/architecture/well-architected/)
- [ECS Best Practices](https://docs.aws.amazon.com/AmazonECS/latest/bestpracticesguide/)
- [VPC Design Patterns](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-design.html)
- [RDS High Availability](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.html)
