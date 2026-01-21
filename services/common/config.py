# Configuration Management
# Centralized settings using Pydantic Settings

from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache

class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    In production, these would be loaded from:
    - AWS Secrets Manager
    - AWS Systems Manager Parameter Store
    - Environment variables in ECS task definition
    """
    
    # Application
    project_name: str = "aws-startup"
    environment: str = "dev"
    log_level: str = "INFO"
    
    # AWS
    aws_region: str = "us-east-1"
    
    # API
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:8000"]
    api_prefix: str = "/api"
    
    # Database (RDS PostgreSQL)
    database_url: str = "postgresql://user:pass@localhost:5432/dbname"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    
    # DynamoDB
    dynamodb_users_table: str = "aws-startup-users-dev"
    dynamodb_sessions_table: str = "aws-startup-sessions-dev"
    dynamodb_orders_table: str = "aws-startup-orders-dev"
    
    # S3
    s3_app_data_bucket: str = "aws-startup-app-data-dev"
    s3_logs_bucket: str = "aws-startup-logs-dev"
    s3_backups_bucket: str = "aws-startup-backups-dev"
    
    # SQS
    sqs_background_jobs_queue: str = "aws-startup-background-jobs-dev"
    
    # SNS
    sns_notifications_topic: str = "aws-startup-notifications-dev"
    
    # Security
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Feature Flags
    enable_metrics: bool = True
    enable_tracing: bool = False
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses lru_cache to avoid re-reading environment variables.
    """
    return Settings()
