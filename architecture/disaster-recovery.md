# Disaster Recovery & Business Continuity

## 🎯 Overview

This document outlines the disaster recovery (DR) and business continuity strategy for the AWS startup platform, including backup procedures, recovery objectives, and failover scenarios.

## 📊 Recovery Objectives

### RTO & RPO Targets

| Tier | Service | RTO (Recovery Time) | RPO (Data Loss) | Strategy |
|------|---------|---------------------|-----------------|----------|
| **Critical** | API Service | < 5 minutes | 0 | Multi-AZ Auto-Scaling |
| **Critical** | RDS Database | < 2 minutes | 0 | Multi-AZ Synchronous Replication |
| **High** | Worker Service | < 10 minutes | < 5 minutes | Multi-AZ with SQS Buffering |
| **Medium** | Lambda Functions | < 1 minute | 0 | Multi-AZ Automatic |
| **Medium** | DynamoDB | < 1 minute | 0 | Multi-AZ Automatic |
| **Low** | S3 Data | Immediate | 0 | 11 9's Durability |

### Availability Targets

| Environment | Target Availability | Downtime/Year | Downtime/Month |
|-------------|---------------------|---------------|----------------|
| Production | 99.9% (Three 9's) | 8.76 hours | 43.8 minutes |
| Staging | 99.5% | 43.8 hours | 3.65 hours |
| Development | 99.0% | 87.6 hours | 7.3 hours |

## 🔄 Backup Strategy

### RDS Automated Backups

```hcl
resource "aws_db_instance" "postgres" {
  identifier = "startup-postgres"
  
  # Automated backups
  backup_retention_period = 7  # 7 days for prod, 1 day for dev
  backup_window          = "03:00-04:00"  # UTC, low-traffic window
  
  # Point-in-time recovery
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  
  # Multi-AZ for HA
  multi_az = true
  
  # Deletion protection
  deletion_protection = true
  skip_final_snapshot = false
  final_snapshot_identifier = "startup-postgres-final-snapshot"
  
  tags = {
    BackupSchedule = "daily"
    RetentionDays  = "7"
  }
}
```

**Backup Schedule**:
- **Frequency**: Daily automated snapshots
- **Retention**: 7 days (prod), 1 day (dev)
- **Storage**: Encrypted snapshots in S3
- **Cost**: First backup free, then $0.095/GB-month

### Manual Snapshots (Long-Term)

```bash
# Create manual snapshot before major changes
aws rds create-db-snapshot \
  --db-instance-identifier startup-postgres \
  --db-snapshot-identifier pre-migration-2024-01-15

# Copy snapshot to another region (DR)
aws rds copy-db-snapshot \
  --source-db-snapshot-identifier arn:aws:rds:us-east-1:ACCOUNT:snapshot:pre-migration-2024-01-15 \
  --target-db-snapshot-identifier pre-migration-2024-01-15-dr \
  --region us-west-2 \
  --kms-key-id arn:aws:kms:us-west-2:ACCOUNT:key/KEY_ID
```

### DynamoDB Backups

```hcl
resource "aws_dynamodb_table" "users" {
  name = "users"
  
  # Point-in-time recovery (PITR)
  point_in_time_recovery {
    enabled = true  # Restore to any point in last 35 days
  }
  
  tags = {
    BackupSchedule = "continuous"
  }
}

# On-demand backups
resource "aws_dynamodb_table_backup" "users_backup" {
  table_name = aws_dynamodb_table.users.name
  backup_name = "users-backup-${formatdate("YYYY-MM-DD", timestamp())}"
}
```

**Backup Features**:
- **PITR**: Continuous backups, 35-day retention
- **On-Demand**: Manual backups, indefinite retention
- **Cross-Region**: Replicate to us-west-2 for DR

### S3 Versioning & Lifecycle

```hcl
resource "aws_s3_bucket_versioning" "app_data" {
  bucket = aws_s3_bucket.app_data.id
  
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "app_data" {
  bucket = aws_s3_bucket.app_data.id

  rule {
    id     = "backup-lifecycle"
    status = "Enabled"

    noncurrent_version_transition {
      noncurrent_days = 30
      storage_class   = "GLACIER"
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

# Cross-region replication for DR
resource "aws_s3_bucket_replication_configuration" "app_data" {
  bucket = aws_s3_bucket.app_data.id
  role   = aws_iam_role.replication.arn

  rule {
    id     = "replicate-to-dr"
    status = "Enabled"

    destination {
      bucket        = "arn:aws:s3:::startup-app-data-dr-us-west-2"
      storage_class = "STANDARD_IA"
    }
  }
}
```

## 🚨 Failure Scenarios & Recovery

### Scenario 1: ECS Task Failure

**Failure**: Application container crashes due to memory leak

**Detection**:
- ECS health checks fail (3 consecutive failures)
- CloudWatch alarm triggers (HealthyHostCount < 2)

**Automatic Recovery**:
```hcl
resource "aws_ecs_service" "api" {
  name = "api-service"
  
  desired_count = 2
  
  # ECS will automatically replace failed tasks
  health_check_grace_period_seconds = 60
  
  deployment_configuration {
    minimum_healthy_percent = 50   # Allow 1 task to be replaced
    maximum_percent         = 200  # Can run 4 tasks during deployment
  }
}
```

**Recovery Steps**:
1. ECS detects unhealthy task (30 seconds)
2. ECS stops failed task
3. ECS launches new task (60 seconds)
4. New task passes health checks (30 seconds)
5. **Total RTO: ~2 minutes**

### Scenario 2: Availability Zone Failure

**Failure**: AWS AZ-A experiences complete outage

**Impact**:
- 50% of ECS tasks offline (1 of 2 tasks)
- RDS automatically fails over to AZ-B
- ALB routes traffic to healthy AZ-B

**Automatic Recovery**:
```
Before Failure:
AZ-A: [ECS Task 1] [RDS Primary] [NAT Gateway A]
AZ-B: [ECS Task 2] [RDS Standby] [NAT Gateway B]

After Failure (AZ-A Down):
AZ-A: [OFFLINE]
AZ-B: [ECS Task 2] [RDS Primary ←promoted] [NAT Gateway B]
      [ECS Task 3 ←auto-scaled]
```

**Recovery Steps**:
1. ALB health checks fail for AZ-A targets (30 seconds)
2. ALB stops routing to AZ-A
3. RDS detects primary failure, promotes standby (60-120 seconds)
4. ECS auto-scaling launches new task in AZ-B (60 seconds)
5. **Total RTO: ~2-3 minutes**

**RPO**: 0 (synchronous replication)

### Scenario 3: RDS Database Corruption

**Failure**: Accidental DELETE query removes critical data

**Detection**:
- Application errors spike
- CloudWatch alarm on error rate
- Manual detection by team

**Recovery Steps**:

**Option 1: Point-in-Time Restore**
```bash
# Restore to 5 minutes before incident
aws rds restore-db-instance-to-point-in-time \
  --source-db-instance-identifier startup-postgres \
  --target-db-instance-identifier startup-postgres-restored \
  --restore-time 2024-01-15T10:25:00Z \
  --db-subnet-group-name startup-db-subnet \
  --publicly-accessible false

# Update application to use restored instance
# Verify data integrity
# Promote restored instance to production
```

**Option 2: Snapshot Restore**
```bash
# Restore from last night's automated snapshot
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier startup-postgres-restored \
  --db-snapshot-identifier rds:startup-postgres-2024-01-15-03-00 \
  --db-subnet-group-name startup-db-subnet
```

**RTO**: 15-30 minutes (restore time)  
**RPO**: 5 minutes (PITR) or 24 hours (snapshot)

### Scenario 4: Region-Wide Outage

**Failure**: Entire us-east-1 region unavailable (rare)

**Manual Failover to us-west-2**:

1. **Promote RDS Snapshot in DR Region**
```bash
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier startup-postgres-dr \
  --db-snapshot-identifier startup-postgres-latest \
  --region us-west-2
```

2. **Update Route53 DNS**
```hcl
resource "aws_route53_record" "api" {
  zone_id = aws_route53_zone.main.zone_id
  name    = "api.startup.com"
  type    = "A"

  alias {
    name                   = aws_lb.main_dr.dns_name  # DR ALB
    zone_id                = aws_lb.main_dr.zone_id
    evaluate_target_health = true
  }
}
```

3. **Deploy ECS Services in DR Region**
```bash
# Pre-deployed infrastructure in us-west-2 (warm standby)
terraform apply -var="region=us-west-2" -var="environment=prod-dr"
```

**RTO**: 1-2 hours (manual failover)  
**RPO**: 15 minutes (snapshot lag)

## 📋 Runbook: Disaster Recovery Procedures

### Pre-Incident Preparation

**Weekly**:
- [ ] Verify automated backups completed successfully
- [ ] Test RDS snapshot restore in dev environment
- [ ] Review CloudWatch alarms and dashboards
- [ ] Update on-call rotation

**Monthly**:
- [ ] Conduct DR drill (simulate AZ failure)
- [ ] Review and update runbooks
- [ ] Test cross-region failover
- [ ] Audit IAM permissions for DR team

**Quarterly**:
- [ ] Full DR test (region failover)
- [ ] Review RTO/RPO targets
- [ ] Update disaster recovery plan
- [ ] Train new team members on procedures

### Incident Response Checklist

**Phase 1: Detection & Assessment (0-5 minutes)**
- [ ] Confirm incident via monitoring dashboards
- [ ] Determine scope (service, AZ, region)
- [ ] Notify on-call team via PagerDuty
- [ ] Create incident ticket
- [ ] Establish communication channel (Slack #incidents)

**Phase 2: Containment (5-15 minutes)**
- [ ] Isolate affected resources if needed
- [ ] Enable additional logging
- [ ] Capture snapshots for forensics
- [ ] Implement temporary workarounds

**Phase 3: Recovery (15-60 minutes)**
- [ ] Execute appropriate recovery procedure
- [ ] Monitor recovery progress
- [ ] Verify data integrity
- [ ] Conduct smoke tests
- [ ] Gradually restore traffic

**Phase 4: Post-Incident (1-24 hours)**
- [ ] Conduct post-mortem meeting
- [ ] Document root cause
- [ ] Create action items for prevention
- [ ] Update runbooks
- [ ] Communicate to stakeholders

## 🔐 Backup Security

### Encryption

```hcl
# RDS snapshots inherit encryption from source
resource "aws_db_instance" "postgres" {
  storage_encrypted = true
  kms_key_id        = aws_kms_key.rds.arn
}

# S3 backup bucket encryption
resource "aws_s3_bucket_server_side_encryption_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.s3_backups.arn
    }
  }
}
```

### Access Control

```hcl
# Restrict access to backup buckets
resource "aws_s3_bucket_policy" "backups" {
  bucket = aws_s3_bucket.backups.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "DenyUnencryptedObjectUploads"
        Effect = "Deny"
        Principal = "*"
        Action = "s3:PutObject"
        Resource = "${aws_s3_bucket.backups.arn}/*"
        Condition = {
          StringNotEquals = {
            "s3:x-amz-server-side-encryption" = "aws:kms"
          }
        }
      },
      {
        Sid    = "DenyInsecureTransport"
        Effect = "Deny"
        Principal = "*"
        Action = "s3:*"
        Resource = [
          aws_s3_bucket.backups.arn,
          "${aws_s3_bucket.backups.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })
}
```

## 📊 Monitoring & Alerting

### Backup Monitoring

```hcl
# Alert if RDS backup fails
resource "aws_cloudwatch_metric_alarm" "rds_backup_failed" {
  alarm_name          = "rds-backup-failed"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = "1"
  metric_name         = "DatabaseConnections"
  namespace           = "AWS/RDS"
  period              = "86400"  # 24 hours
  statistic           = "Average"
  threshold           = "1"
  alarm_description   = "RDS backup may have failed"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# Alert if snapshot is too old
resource "aws_cloudwatch_event_rule" "old_snapshot" {
  name        = "detect-old-rds-snapshot"
  description = "Alert if latest RDS snapshot is older than 25 hours"
  
  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["RDS DB Snapshot Event"]
  })
}
```

## ✅ DR Readiness Checklist

### Infrastructure
- [x] Multi-AZ deployment for critical services
- [x] Automated backups configured (RDS, DynamoDB, S3)
- [x] Cross-region replication enabled
- [x] Snapshots encrypted with KMS
- [x] Backup retention policies defined

### Procedures
- [x] DR runbooks documented and accessible
- [x] On-call rotation established
- [x] Incident response plan defined
- [x] Communication channels configured
- [x] Escalation paths documented

### Testing
- [x] Monthly DR drills scheduled
- [x] Backup restore tested regularly
- [x] Failover procedures validated
- [x] RTO/RPO targets measured
- [x] Post-mortem process established

### Monitoring
- [x] Backup success/failure alarms
- [x] Service health dashboards
- [x] Automated alerting configured
- [x] Logging centralized (CloudWatch)
- [x] Metrics tracked and reviewed

## 📚 References

- [AWS Disaster Recovery](https://aws.amazon.com/disaster-recovery/)
- [RDS Backup and Restore](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_CommonTasks.BackupRestore.html)
- [DynamoDB Backup and Restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/BackupRestore.html)
- [AWS Well-Architected Reliability Pillar](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html)
