output "vpc_id" {
  description = "ID of the VPC"
  value       = module.vpc.vpc_id
}

output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = module.alb.alb_dns_name
}

output "rds_endpoint" {
  description = "RDS instance endpoint"
  value       = module.rds.db_instance_endpoint
}

output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = module.ecs.cluster_name
}

output "ecr_api_repository_url" {
  description = "URL of the API ECR repository"
  value       = module.ecr.api_repository_url
}

output "ecr_worker_repository_url" {
  description = "URL of the worker ECR repository"
  value       = module.ecr.worker_repository_url
}

output "dynamodb_users_table" {
  description = "Name of the DynamoDB users table"
  value       = module.dynamodb.users_table_name
}

output "s3_app_data_bucket" {
  description = "Name of the S3 application data bucket"
  value       = module.s3.app_data_bucket_name
}
