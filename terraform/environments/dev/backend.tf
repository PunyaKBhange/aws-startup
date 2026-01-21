# Terraform backend configuration for state management
# This file should be configured before running terraform init

terraform {
  backend "s3" {
    # Backend configuration
    # Note: This is conceptual - in real deployment, create S3 bucket and DynamoDB table first
    
    # bucket         = "aws-startup-terraform-state-dev"
    # key            = "dev/terraform.tfstate"
    # region         = "us-east-1"
    # encrypt        = true
    # dynamodb_table = "terraform-state-lock"
    # kms_key_id     = "arn:aws:kms:us-east-1:ACCOUNT_ID:key/KEY_ID"
  }
}

# For local development, comment out the backend block above and use local state
# terraform {
#   backend "local" {
#     path = "terraform.tfstate"
#   }
# }
