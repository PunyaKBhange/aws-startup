# Development Environment Configuration
# This file orchestrates all infrastructure modules for the dev environment

terraform {
  backend "s3" {
    bucket         = "aws-startup-terraform-state-dev"
    key            = "dev/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "terraform-state-lock"
  }
}

# Data source for AWS account ID
data "aws_caller_identity" "current" {}

# VPC Module
module "vpc" {
  source = "../../modules/vpc"

  project_name         = var.project_name
  environment          = var.environment
  vpc_cidr             = var.vpc_cidr
  availability_zones   = var.availability_zones
  public_subnet_cidrs  = var.public_subnet_cidrs
  private_subnet_cidrs = var.private_subnet_cidrs
  enable_nat_gateway   = true
  enable_flow_logs     = true
  flow_logs_retention_days = 7
}

# Security Groups Module
module "security_groups" {
  source = "../../modules/security-groups"

  project_name = var.project_name
  environment  = var.environment
  vpc_id       = module.vpc.vpc_id
  vpc_cidr     = module.vpc.vpc_cidr
}

# S3 Buckets Module
module "s3" {
  source = "../../modules/s3"

  project_name = var.project_name
  environment  = var.environment
  account_id   = data.aws_caller_identity.current.account_id
}

# ECR Repositories Module
module "ecr" {
  source = "../../modules/ecr"

  project_name = var.project_name
  environment  = var.environment
}

# DynamoDB Tables Module
module "dynamodb" {
  source = "../../modules/dynamodb"

  project_name                  = var.project_name
  environment                   = var.environment
  billing_mode                  = "PAY_PER_REQUEST"
  enable_point_in_time_recovery = true
}

# Application Load Balancer Module
module "alb" {
  source = "../../modules/alb"

  project_name           = var.project_name
  environment            = var.environment
  vpc_id                 = module.vpc.vpc_id
  public_subnet_ids      = module.vpc.public_subnet_ids
  alb_security_group_id  = module.security_groups.alb_security_group_id
  certificate_arn        = var.acm_certificate_arn
  enable_access_logs     = false  # Disabled for dev
  access_logs_bucket     = module.s3.logs_bucket_name
}

# RDS PostgreSQL Module
module "rds" {
  source = "../../modules/rds"

  project_name           = var.project_name
  environment            = var.environment
  private_subnet_ids     = module.vpc.private_subnet_ids
  rds_security_group_id  = module.security_groups.rds_security_group_id
  
  # Dev-specific settings
  instance_class          = "db.t3.medium"
  allocated_storage       = 100
  max_allocated_storage   = 200
  multi_az                = false  # Single-AZ for dev cost savings
  backup_retention_period = 1
  deletion_protection     = false
  skip_final_snapshot     = true
  
  master_username = var.db_master_username
  master_password = var.db_master_password
}

# ECS Cluster and Services Module
module "ecs" {
  source = "../../modules/ecs"

  project_name           = var.project_name
  environment            = var.environment
  aws_region             = var.aws_region
  private_subnet_ids     = module.vpc.private_subnet_ids
  ecs_security_group_id  = module.security_groups.ecs_security_group_id
  api_target_group_arn   = module.alb.api_target_group_arn
  alb_listener_arn       = module.alb.http_listener_arn
  ecr_repository_url     = module.ecr.api_repository_url
  
  # Dev-specific settings
  api_cpu            = 512
  api_memory         = 1024
  api_desired_count  = 1  # Single task for dev
  api_min_capacity   = 1
  api_max_capacity   = 3
  
  worker_cpu           = 512
  worker_memory        = 1024
  worker_desired_count = 1
  
  log_retention_days = 7
  log_level          = "DEBUG"
  
  # AWS service ARNs for IAM permissions
  dynamodb_table_arns = [
    module.dynamodb.users_table_arn,
    module.dynamodb.sessions_table_arn,
    module.dynamodb.orders_table_arn
  ]
  
  s3_bucket_arns = [
    "${module.s3.app_data_bucket_arn}/*"
  ]
  
  sqs_queue_arns = []  # Will be added when SQS module is created
  sns_topic_arns = []  # Will be added when SNS module is created
}
