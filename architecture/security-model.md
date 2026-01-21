# Security Model

## 🔐 Overview

This document outlines the comprehensive security architecture for the AWS startup platform, implementing defense-in-depth principles across network, identity, data, application, and monitoring layers.

## 🎯 Security Principles

1. **Least Privilege**: Grant minimum permissions necessary
2. **Defense in Depth**: Multiple layers of security controls
3. **Encryption Everywhere**: Data at rest and in transit
4. **Zero Trust**: Verify explicitly, assume breach
5. **Automation**: Security as code, automated compliance

## 🛡️ Security Layers

### Layer 1: Network Security

#### VPC Isolation

```
┌─────────────────────────────────────────────────────────┐
│                    Internet Gateway                      │
│                  (Public Traffic Only)                   │
└────────────────────────┬────────────────────────────────┘
                         │
                         │ HTTPS (443)
                         │
┌────────────────────────▼────────────────────────────────┐
│              Public Subnet (DMZ)                         │
│  ┌──────────────────────────────────────────┐           │
│  │  Application Load Balancer               │           │
│  │  Security Group: allow 443 from 0.0.0.0/0│           │
│  └──────────────────────────────────────────┘           │
└────────────────────────┬────────────────────────────────┘
                         │
                         │ Internal (8000)
                         │
┌────────────────────────▼────────────────────────────────┐
│              Private Subnet (Application)                │
│  ┌──────────────────────────────────────────┐           │
│  │  ECS Tasks (API, Worker)                 │           │
│  │  Security Group: allow 8000 from ALB SG  │           │
│  └──────────────────────────────────────────┘           │
└────────────────────────┬────────────────────────────────┘
                         │
                         │ PostgreSQL (5432)
                         │
┌────────────────────────▼────────────────────────────────┐
│              Private Subnet (Data)                       │
│  ┌──────────────────────────────────────────┐           │
│  │  RDS PostgreSQL                          │           │
│  │  Security Group: allow 5432 from ECS SG  │           │
│  └──────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────┘
```

**Controls**:
- ✅ No direct internet access to compute/data layers
- ✅ NAT Gateway for outbound traffic only
- ✅ Security groups as virtual firewalls
- ✅ Network ACLs for subnet-level filtering

#### Security Group Rules

**ALB Security Group**:
```hcl
ingress {
  from_port   = 443
  to_port     = 443
  protocol    = "tcp"
  cidr_blocks = ["0.0.0.0/0"]  # Public HTTPS
}

egress {
  from_port   = 8000
  to_port     = 8000
  protocol    = "tcp"
  security_groups = [ecs_security_group_id]  # To ECS only
}
```

**ECS Security Group**:
```hcl
ingress {
  from_port       = 8000
  to_port         = 8000
  protocol        = "tcp"
  security_groups = [alb_security_group_id]  # From ALB only
}

egress {
  from_port   = 5432
  to_port     = 5432
  protocol    = "tcp"
  security_groups = [rds_security_group_id]  # To RDS only
}

egress {
  from_port   = 443
  to_port     = 443
  protocol    = "tcp"
  cidr_blocks = ["0.0.0.0/0"]  # AWS API calls
}
```

**RDS Security Group**:
```hcl
ingress {
  from_port       = 5432
  to_port         = 5432
  protocol        = "tcp"
  security_groups = [ecs_security_group_id]  # From ECS only
}

# No egress rules (database doesn't initiate connections)
```

### Layer 2: Identity & Access Management

#### IAM Role Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   IAM Roles (No Keys)                    │
└─────────────────────────────────────────────────────────┘

ECS Task Execution Role (Infrastructure)
├── Pull images from ECR
├── Write logs to CloudWatch
└── Read secrets from Secrets Manager

ECS Task Role - API Service (Application)
├── Read/Write DynamoDB tables
├── Read/Write S3 buckets (user uploads)
├── Publish to SNS topics
└── Send messages to SQS queues

ECS Task Role - Worker Service
├── Poll SQS queues
├── Read/Write S3 buckets (processing)
├── Read/Write DynamoDB tables
└── Invoke Lambda functions

Lambda Execution Role - Event Processor
├── Read from DynamoDB Streams
├── Write to CloudWatch Logs
└── Publish to SNS topics

Lambda Execution Role - Notifications
├── Read from Secrets Manager (API keys)
├── Publish to SNS/SES
└── Write to CloudWatch Logs
```

#### Example IAM Policy (Least Privilege)

**API Service Task Role**:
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
        "dynamodb:UpdateItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:us-east-1:ACCOUNT_ID:table/users",
        "arn:aws:dynamodb:us-east-1:ACCOUNT_ID:table/sessions"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::app-uploads-bucket/*",
      "Condition": {
        "StringEquals": {
          "s3:x-amz-server-side-encryption": "AES256"
        }
      }
    },
    {
      "Effect": "Allow",
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:us-east-1:ACCOUNT_ID:background-jobs"
    }
  ]
}
```

**Key Principles**:
- ✅ No wildcard (*) actions or resources
- ✅ Specific table/bucket ARNs only
- ✅ Conditions enforce encryption
- ✅ No cross-service permissions unless required

### Layer 3: Data Protection

#### Encryption at Rest

**RDS PostgreSQL**:
```hcl
resource "aws_db_instance" "postgres" {
  storage_encrypted = true
  kms_key_id        = aws_kms_key.rds.arn
  
  # Automated backups also encrypted
  backup_retention_period = 7
}
```

**DynamoDB**:
```hcl
resource "aws_dynamodb_table" "users" {
  server_side_encryption {
    enabled     = true
    kms_key_arn = aws_kms_key.dynamodb.arn
  }
  
  point_in_time_recovery {
    enabled = true
  }
}
```

**S3 Buckets**:
```hcl
resource "aws_s3_bucket" "app_data" {
  bucket = "startup-app-data"
  
  server_side_encryption_configuration {
    rule {
      apply_server_side_encryption_by_default {
        sse_algorithm     = "aws:kms"
        kms_master_key_id = aws_kms_key.s3.arn
      }
    }
  }
  
  versioning {
    enabled = true
  }
}
```

**KMS Key Management**:
```hcl
resource "aws_kms_key" "rds" {
  description             = "RDS encryption key"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  
  tags = {
    Purpose = "RDS encryption"
  }
}

resource "aws_kms_alias" "rds" {
  name          = "alias/rds-encryption"
  target_key_id = aws_kms_key.rds.key_id
}
```

#### Encryption in Transit

**TLS Configuration**:
- ✅ ALB: TLS 1.2+ only, strong cipher suites
- ✅ RDS: SSL/TLS required for connections
- ✅ S3: HTTPS endpoints only
- ✅ DynamoDB: HTTPS API calls
- ✅ Internal: Service-to-service encryption

**ALB Listener**:
```hcl
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS-1-2-2017-01"
  certificate_arn   = aws_acm_certificate.main.arn
  
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}
```

#### Secrets Management

**AWS Secrets Manager**:
```python
# services/common/config.py
import boto3
import json

def get_secret(secret_name):
    """Retrieve secret from AWS Secrets Manager"""
    client = boto3.client('secretsmanager', region_name='us-east-1')
    
    try:
        response = client.get_secret_value(SecretId=secret_name)
        return json.loads(response['SecretString'])
    except Exception as e:
        # Log error, raise exception
        raise

# Usage in application
db_credentials = get_secret('prod/rds/postgres')
DATABASE_URL = f"postgresql://{db_credentials['username']}:{db_credentials['password']}@{db_credentials['host']}/mydb"
```

**Secrets Rotation**:
```hcl
resource "aws_secretsmanager_secret" "rds_password" {
  name = "prod/rds/postgres"
  
  rotation_rules {
    automatically_after_days = 30
  }
}

resource "aws_secretsmanager_secret_rotation" "rds" {
  secret_id           = aws_secretsmanager_secret.rds_password.id
  rotation_lambda_arn = aws_lambda_function.rotate_secret.arn
  
  rotation_rules {
    automatically_after_days = 30
  }
}
```

### Layer 4: Application Security

#### Input Validation (Pydantic)

```python
# services/api/schemas/user.py
from pydantic import BaseModel, EmailStr, constr, validator
from typing import Optional

class UserCreate(BaseModel):
    email: EmailStr  # Validates email format
    username: constr(min_length=3, max_length=50, regex=r'^[a-zA-Z0-9_]+$')
    password: constr(min_length=8)
    
    @validator('password')
    def password_strength(cls, v):
        if not any(char.isdigit() for char in v):
            raise ValueError('Password must contain at least one digit')
        if not any(char.isupper() for char in v):
            raise ValueError('Password must contain at least one uppercase letter')
        return v

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    username: str
    # Never return password
    
    class Config:
        orm_mode = True
```

#### SQL Injection Prevention

```python
# services/api/models/user.py
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import Session
from services.common.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    username = Column(String, unique=True)

# Safe query using ORM (prevents SQL injection)
def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

# NEVER do this:
# db.execute(f"SELECT * FROM users WHERE email = '{email}'")  # VULNERABLE!
```

#### CORS Configuration

```python
# services/api/app.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Strict CORS policy
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://app.startup.com",
        "https://www.startup.com"
    ],  # No wildcards in production
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=3600,
)
```

#### Rate Limiting

```python
# services/api/app.py
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.get("/api/users")
@limiter.limit("100/minute")  # 100 requests per minute per IP
async def list_users():
    return {"users": []}
```

### Layer 5: Monitoring & Compliance

#### CloudTrail (API Audit Logging)

```hcl
resource "aws_cloudtrail" "main" {
  name                          = "startup-platform-trail"
  s3_bucket_name                = aws_s3_bucket.cloudtrail.id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = true
  
  event_selector {
    read_write_type           = "All"
    include_management_events = true
    
    data_resource {
      type   = "AWS::S3::Object"
      values = ["arn:aws:s3:::*/"]
    }
  }
}
```

#### GuardDuty (Threat Detection)

```hcl
resource "aws_guardduty_detector" "main" {
  enable = true
  
  datasources {
    s3_logs {
      enable = true
    }
    kubernetes {
      audit_logs {
        enable = true
      }
    }
  }
}

resource "aws_guardduty_filter" "high_severity" {
  name        = "high-severity-findings"
  action      = "ARCHIVE"
  detector_id = aws_guardduty_detector.main.id
  rank        = 1
  
  finding_criteria {
    criterion {
      field  = "severity"
      equals = ["8", "9", "10"]
    }
  }
}
```

#### Security Hub (Compliance)

```hcl
resource "aws_securityhub_account" "main" {}

resource "aws_securityhub_standards_subscription" "cis" {
  depends_on    = [aws_securityhub_account.main]
  standards_arn = "arn:aws:securityhub:us-east-1::standards/cis-aws-foundations-benchmark/v/1.4.0"
}

resource "aws_securityhub_standards_subscription" "pci_dss" {
  depends_on    = [aws_securityhub_account.main]
  standards_arn = "arn:aws:securityhub:us-east-1::standards/pci-dss/v/3.2.1"
}
```

## 🚨 Security Incident Response

### Detection

1. **CloudWatch Alarms**: Automated alerts for anomalies
2. **GuardDuty**: Threat intelligence and ML-based detection
3. **Access Logs**: ALB, S3, CloudTrail analysis
4. **Application Logs**: Error patterns, failed auth attempts

### Response Playbook

**Suspected Breach**:
1. Isolate affected resources (security group rules)
2. Snapshot EBS volumes, RDS databases for forensics
3. Rotate all credentials (Secrets Manager, IAM keys)
4. Review CloudTrail logs for unauthorized API calls
5. Engage incident response team

**Data Exfiltration**:
1. Block suspicious IPs via security groups/WAF
2. Review S3 access logs, VPC Flow Logs
3. Enable S3 Object Lock for critical data
4. Notify affected users (GDPR compliance)

## ✅ Security Checklist

### Network
- [x] VPC with private subnets for compute/data
- [x] Security groups with least privilege
- [x] No public IPs on ECS tasks or RDS
- [x] NAT Gateway for outbound traffic only
- [x] VPC Flow Logs enabled

### Identity
- [x] IAM roles (no long-lived access keys)
- [x] Least privilege policies
- [x] MFA for human access
- [x] Service-linked roles for AWS services
- [x] Regular access reviews

### Data
- [x] Encryption at rest (KMS) for all data stores
- [x] Encryption in transit (TLS 1.2+)
- [x] Secrets Manager for credentials
- [x] Automated secret rotation
- [x] S3 versioning and lifecycle policies

### Application
- [x] Input validation (Pydantic schemas)
- [x] SQL injection prevention (ORM)
- [x] CORS restrictions
- [x] Rate limiting
- [x] Security headers (HSTS, CSP, X-Frame-Options)

### Monitoring
- [x] CloudTrail enabled (all regions)
- [x] GuardDuty threat detection
- [x] Security Hub compliance checks
- [x] CloudWatch alarms for security events
- [x] Automated incident response

## 📚 References

- [AWS Security Best Practices](https://aws.amazon.com/architecture/security-identity-compliance/)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [CIS AWS Foundations Benchmark](https://www.cisecurity.org/benchmark/amazon_web_services)
- [AWS Well-Architected Security Pillar](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)
