# Cost Strategy

## 💰 Overview

This document outlines the cost optimization strategy for the AWS startup platform, demonstrating how to build a production-grade cloud infrastructure while maintaining cost efficiency suitable for a growing startup.

## 🎯 Cost Principles

1. **Right-Sizing**: Match resources to actual workload requirements
2. **Auto-Scaling**: Scale resources based on demand
3. **Lifecycle Management**: Archive or delete unused data
4. **Reserved Capacity**: Commit to predictable workloads
5. **Monitoring**: Track and optimize continuously

## 📊 Cost Breakdown

### Development Environment (Monthly)

| Service | Configuration | Monthly Cost | Annual Cost |
|---------|--------------|--------------|-------------|
| **Compute** |
| ECS Fargate (API) | 1 task × 0.5 vCPU × 1GB × 730h | $18.25 | $219 |
| ECS Fargate (Worker) | 1 task × 0.5 vCPU × 1GB × 730h | $18.25 | $219 |
| Lambda | 1M invocations, 512MB, 1s avg | $2.00 | $24 |
| **Networking** |
| ALB | Fixed + 1GB/day processing | $18.50 | $222 |
| NAT Gateway | 1 gateway + 10GB/day | $35.00 | $420 |
| **Database** |
| RDS (db.t3.medium) | Single-AZ, 100GB GP3 | $58.40 | $701 |
| DynamoDB | On-demand, 1M reads, 500K writes | $8.00 | $96 |
| **Storage** |
| S3 Standard | 50GB storage + requests | $3.50 | $42 |
| ECR | 10GB container images | $1.00 | $12 |
| **Monitoring** |
| CloudWatch Logs | 10GB ingestion, 7-day retention | $6.00 | $72 |
| CloudWatch Metrics | Custom metrics, alarms | $4.00 | $48 |
| **Security** |
| Secrets Manager | 5 secrets | $2.00 | $24 |
| KMS | 3 keys, 10K requests | $3.00 | $36 |
| **Total** | | **~$178/month** | **~$2,135/year** |

### Production Environment (Monthly)

| Service | Configuration | Monthly Cost | Annual Cost |
|---------|--------------|--------------|-------------|
| **Compute** |
| ECS Fargate (API) | 4 tasks × 0.5 vCPU × 1GB × 730h | $73.00 | $876 |
| ECS Fargate (Worker) | 2 tasks × 0.5 vCPU × 1GB × 730h | $36.50 | $438 |
| Lambda | 10M invocations, 512MB, 1s avg | $18.00 | $216 |
| **Networking** |
| ALB | Fixed + 10GB/day processing | $25.00 | $300 |
| NAT Gateway (2 AZs) | 2 gateways + 50GB/day | $95.00 | $1,140 |
| CloudFront | 100GB transfer, 1M requests | $12.00 | $144 |
| **Database** |
| RDS (db.t3.medium) | Multi-AZ, 200GB GP3 | $125.00 | $1,500 |
| RDS Read Replica | db.t3.medium, 200GB GP3 | $62.50 | $750 |
| DynamoDB | On-demand, 10M reads, 5M writes | $75.00 | $900 |
| ElastiCache Redis | cache.t3.micro | $12.00 | $144 |
| **Storage** |
| S3 Standard | 200GB storage | $5.00 | $60 |
| S3 Intelligent-Tiering | 500GB | $11.50 | $138 |
| S3 Glacier | 1TB archives | $4.00 | $48 |
| ECR | 50GB container images | $5.00 | $60 |
| **Backup** |
| RDS Automated Backups | 200GB × 7 days | $20.00 | $240 |
| S3 Versioning | 100GB previous versions | $2.50 | $30 |
| **Monitoring** |
| CloudWatch Logs | 50GB ingestion, 30-day retention | $28.00 | $336 |
| CloudWatch Metrics | Custom metrics, alarms | $15.00 | $180 |
| X-Ray | 1M traces/month | $5.00 | $60 |
| **Security** |
| Secrets Manager | 15 secrets | $6.00 | $72 |
| KMS | 5 keys, 100K requests | $5.00 | $60 |
| GuardDuty | Threat detection | $15.00 | $180 |
| WAF | Web application firewall | $10.00 | $120 |
| **Total** | | **~$666/month** | **~$7,992/year** |

## 🔧 Optimization Strategies

### 1. Compute Optimization

#### ECS Fargate Right-Sizing

**Before Optimization**:
```hcl
resource "aws_ecs_task_definition" "api" {
  cpu    = "1024"  # 1 vCPU
  memory = "2048"  # 2GB
}
# Cost: $36.50/task/month
```

**After Optimization** (based on CloudWatch metrics):
```hcl
resource "aws_ecs_task_definition" "api" {
  cpu    = "512"   # 0.5 vCPU (avg utilization: 30%)
  memory = "1024"  # 1GB (avg utilization: 40%)
}
# Cost: $18.25/task/month
# Savings: 50% ($18.25/month per task)
```

#### Auto-Scaling Configuration

```hcl
resource "aws_appautoscaling_target" "ecs_target" {
  max_capacity       = 10
  min_capacity       = 2
  resource_id        = "service/${aws_ecs_cluster.main.name}/${aws_ecs_service.api.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
}

resource "aws_appautoscaling_policy" "ecs_policy" {
  name               = "scale-based-on-cpu"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.ecs_target.resource_id
  scalable_dimension = aws_appautoscaling_target.ecs_target.scalable_dimension
  service_namespace  = aws_appautoscaling_target.ecs_target.service_namespace

  target_tracking_scaling_policy_configuration {
    target_value       = 70.0
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
  }
}

# Schedule-based scaling for predictable patterns
resource "aws_appautoscaling_scheduled_action" "scale_down_night" {
  name               = "scale-down-night"
  service_namespace  = aws_appautoscaling_target.ecs_target.service_namespace
  resource_id        = aws_appautoscaling_target.ecs_target.resource_id
  scalable_dimension = aws_appautoscaling_target.ecs_target.scalable_dimension
  schedule           = "cron(0 22 * * ? *)"  # 10 PM UTC

  scalable_target_action {
    min_capacity = 1
    max_capacity = 3
  }
}

resource "aws_appautoscaling_scheduled_action" "scale_up_morning" {
  name               = "scale-up-morning"
  service_namespace  = aws_appautoscaling_target.ecs_target.service_namespace
  resource_id        = aws_appautoscaling_target.ecs_target.resource_id
  scalable_dimension = aws_appautoscaling_target.ecs_target.scalable_dimension
  schedule           = "cron(0 6 * * ? *)"  # 6 AM UTC

  scalable_target_action {
    min_capacity = 2
    max_capacity = 10
  }
}
```

**Savings**: 40% reduction during off-peak hours (16 hours/day)

#### Lambda Optimization

```python
# Optimize memory allocation (CPU scales with memory)
# Test different memory sizes to find sweet spot

# 128MB: $0.0000002083/100ms = Slow execution (3s)
# 512MB: $0.0000008333/100ms = Fast execution (1s) ← Optimal
# 1024MB: $0.0000016667/100ms = Faster (0.8s) but more expensive

# Optimal: 512MB with 1s execution
# Cost: $0.0083 per 1000 invocations
```

### 2. Database Optimization

#### RDS Reserved Instances

**On-Demand Pricing**:
- db.t3.medium Multi-AZ: $0.171/hour
- Monthly: $125/month
- Annual: $1,500/year

**1-Year Reserved Instance (No Upfront)**:
- Hourly: $0.111/hour
- Monthly: $81/month
- Annual: $972/year
- **Savings: 35% ($528/year)**

**3-Year Reserved Instance (All Upfront)**:
- Upfront: $1,752
- Effective monthly: $49/month
- **Savings: 61% ($912/year)**

```hcl
# Conceptual reservation (done via AWS Console)
# resource "aws_db_instance" "postgres" {
#   instance_class = "db.t3.medium"
#   # Purchase RI separately for cost savings
# }
```

#### RDS Storage Optimization

```hcl
resource "aws_db_instance" "postgres" {
  allocated_storage     = 100  # Start small
  max_allocated_storage = 500  # Auto-scale as needed
  storage_type          = "gp3"  # gp3 is cheaper than gp2
  iops                  = 3000   # Baseline (included)
  
  # Enable automated backups with lifecycle
  backup_retention_period = 7
  backup_window          = "03:00-04:00"
  maintenance_window     = "sun:04:00-sun:05:00"
}
```

**Savings**: gp3 is 20% cheaper than gp2 for same performance

#### DynamoDB On-Demand vs Provisioned

**On-Demand** (Unpredictable traffic):
- $1.25 per million write requests
- $0.25 per million read requests
- No capacity planning needed

**Provisioned** (Predictable traffic):
- $0.00065 per WCU-hour
- $0.00013 per RCU-hour
- Requires capacity planning

**Example**:
- 1M writes/month, 10M reads/month
- On-Demand: $1.25 + $2.50 = $3.75/month
- Provisioned (5 WCU, 50 RCU): $2.37 + $4.75 = $7.12/month

**Decision**: Use On-Demand for dev, Provisioned for prod if traffic is predictable

### 3. Storage Optimization

#### S3 Lifecycle Policies

```hcl
resource "aws_s3_bucket_lifecycle_configuration" "app_data" {
  bucket = aws_s3_bucket.app_data.id

  rule {
    id     = "transition-to-ia"
    status = "Enabled"

    transition {
      days          = 30
      storage_class = "STANDARD_IA"  # 50% cheaper
    }

    transition {
      days          = 90
      storage_class = "GLACIER_IR"  # 75% cheaper
    }

    transition {
      days          = 180
      storage_class = "DEEP_ARCHIVE"  # 95% cheaper
    }

    expiration {
      days = 365  # Delete after 1 year
    }
  }

  rule {
    id     = "delete-old-versions"
    status = "Enabled"

    noncurrent_version_transition {
      noncurrent_days = 30
      storage_class   = "GLACIER"
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }

  rule {
    id     = "abort-incomplete-uploads"
    status = "Enabled"

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}
```

**Savings**: 70% reduction for archived data

#### S3 Intelligent-Tiering

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "startup-logs-bucket"
}

resource "aws_s3_bucket_intelligent_tiering_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id
  name   = "EntireBucket"

  tiering {
    access_tier = "ARCHIVE_ACCESS"
    days        = 90
  }

  tiering {
    access_tier = "DEEP_ARCHIVE_ACCESS"
    days        = 180
  }
}
```

**Savings**: Automatic cost optimization without manual lifecycle rules

### 4. Network Optimization

#### NAT Gateway Alternatives

**Option 1: NAT Gateway (Current)**
- Cost: $0.045/hour + $0.045/GB processed
- Monthly (1 AZ): $32.85 + data transfer
- High availability, managed service

**Option 2: NAT Instance (Cost-Optimized)**
- t3.nano: $0.0052/hour = $3.80/month
- Requires management, single point of failure
- **Savings: 88% ($29/month)**

**Option 3: VPC Endpoints (Best)**
```hcl
# S3 VPC Endpoint (free)
resource "aws_vpc_endpoint" "s3" {
  vpc_id       = aws_vpc.main.id
  service_name = "com.amazonaws.us-east-1.s3"
  route_table_ids = [aws_route_table.private.id]
}

# DynamoDB VPC Endpoint (free)
resource "aws_vpc_endpoint" "dynamodb" {
  vpc_id       = aws_vpc.main.id
  service_name = "com.amazonaws.us-east-1.dynamodb"
  route_table_ids = [aws_route_table.private.id]
}

# Interface endpoints for other services
resource "aws_vpc_endpoint" "ecr_api" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-east-1.ecr.api"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = aws_subnet.private[*].id
  security_group_ids  = [aws_security_group.vpc_endpoints.id]
}
```

**Savings**: Eliminate NAT Gateway data transfer costs for AWS services

#### CloudFront Caching

```hcl
resource "aws_cloudfront_distribution" "api" {
  enabled = true

  origin {
    domain_name = aws_lb.main.dns_name
    origin_id   = "alb"
  }

  default_cache_behavior {
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    target_origin_id       = "alb"
    viewer_protocol_policy = "redirect-to-https"

    forwarded_values {
      query_string = true
      headers      = ["Authorization"]
      cookies {
        forward = "none"
      }
    }

    min_ttl     = 0
    default_ttl = 3600   # 1 hour
    max_ttl     = 86400  # 24 hours
  }

  price_class = "PriceClass_100"  # US, Canada, Europe only
}
```

**Savings**: Reduce ALB data transfer costs by 60%

### 5. Monitoring Optimization

#### CloudWatch Logs Retention

```hcl
resource "aws_cloudwatch_log_group" "api" {
  name              = "/ecs/api-service"
  retention_in_days = 7  # Dev: 7 days, Prod: 30 days
}

# Export to S3 for long-term storage (cheaper)
resource "aws_cloudwatch_log_subscription_filter" "export_to_s3" {
  name            = "export-logs"
  log_group_name  = aws_cloudwatch_log_group.api.name
  filter_pattern  = ""
  destination_arn = aws_kinesis_firehose_delivery_stream.logs.arn
}

resource "aws_kinesis_firehose_delivery_stream" "logs" {
  name        = "logs-to-s3"
  destination = "s3"

  s3_configuration {
    role_arn   = aws_iam_role.firehose.arn
    bucket_arn = aws_s3_bucket.logs.arn
    prefix     = "cloudwatch-logs/"
    
    compression_format = "GZIP"  # Reduce storage costs
  }
}
```

**Savings**: S3 storage is 75% cheaper than CloudWatch Logs

## 📊 Tagging Strategy

### Cost Allocation Tags

```hcl
locals {
  common_tags = {
    Project     = "aws-startup-platform"
    ManagedBy   = "terraform"
    Environment = var.environment
    CostCenter  = "engineering"
    Owner       = "platform-team"
  }
}

resource "aws_ecs_service" "api" {
  name = "api-service"
  
  tags = merge(local.common_tags, {
    Service = "api"
    Tier    = "application"
  })
}
```

### Cost Allocation Report

Enable in AWS Billing Console:
1. Activate cost allocation tags
2. Create Cost and Usage Report
3. Analyze by tag dimensions

## 📈 Cost Monitoring

### CloudWatch Billing Alarms

```hcl
resource "aws_cloudwatch_metric_alarm" "billing_alarm" {
  alarm_name          = "monthly-billing-alarm"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "1"
  metric_name         = "EstimatedCharges"
  namespace           = "AWS/Billing"
  period              = "21600"  # 6 hours
  statistic           = "Maximum"
  threshold           = "200"  # $200 threshold for dev
  alarm_description   = "Alert when monthly charges exceed $200"
  alarm_actions       = [aws_sns_topic.billing_alerts.arn]

  dimensions = {
    Currency = "USD"
  }
}
```

### AWS Budgets

```hcl
resource "aws_budgets_budget" "monthly" {
  name              = "monthly-budget"
  budget_type       = "COST"
  limit_amount      = "200"
  limit_unit        = "USD"
  time_period_start = "2024-01-01_00:00"
  time_unit         = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = ["team@startup.com"]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = ["team@startup.com"]
  }
}
```

## 💡 Cost Optimization Checklist

### Compute
- [x] Right-size ECS tasks based on CloudWatch metrics
- [x] Implement auto-scaling (target tracking + scheduled)
- [x] Use Fargate Spot for non-critical workloads (70% savings)
- [x] Optimize Lambda memory allocation

### Database
- [x] Purchase RDS Reserved Instances (35-61% savings)
- [x] Use gp3 storage instead of gp2 (20% savings)
- [x] Enable automated backups with lifecycle
- [x] Use DynamoDB on-demand for unpredictable traffic

### Storage
- [x] Implement S3 lifecycle policies
- [x] Use S3 Intelligent-Tiering for unknown access patterns
- [x] Enable S3 versioning with expiration
- [x] Compress CloudWatch Logs exports

### Network
- [x] Use VPC Endpoints for AWS services (eliminate NAT costs)
- [x] Enable CloudFront caching
- [x] Consider NAT Instance for dev environment
- [x] Use ALB instead of multiple ELBs

### Monitoring
- [x] Set appropriate CloudWatch Logs retention
- [x] Export logs to S3 for long-term storage
- [x] Use metric filters instead of custom metrics
- [x] Delete unused CloudWatch dashboards

### General
- [x] Enable cost allocation tags
- [x] Set up billing alarms and budgets
- [x] Review AWS Cost Explorer monthly
- [x] Delete unused resources (old snapshots, AMIs)
- [x] Use AWS Trusted Advisor recommendations

## 📚 Cost Optimization Tools

1. **AWS Cost Explorer**: Visualize and analyze costs
2. **AWS Budgets**: Set custom cost and usage budgets
3. **AWS Trusted Advisor**: Automated cost optimization recommendations
4. **AWS Compute Optimizer**: Right-sizing recommendations
5. **AWS Cost Anomaly Detection**: ML-based anomaly alerts

## 🎯 Target Cost Metrics

| Environment | Monthly Target | Annual Target |
|-------------|----------------|---------------|
| Development | $150-200 | $1,800-2,400 |
| Staging | $300-400 | $3,600-4,800 |
| Production | $600-800 | $7,200-9,600 |

## 📖 References

- [AWS Cost Optimization](https://aws.amazon.com/pricing/cost-optimization/)
- [AWS Well-Architected Cost Optimization Pillar](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
- [AWS Pricing Calculator](https://calculator.aws/)
