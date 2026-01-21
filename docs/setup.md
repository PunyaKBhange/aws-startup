# Setup Guide

## Prerequisites

Before setting up the AWS Startup Platform, ensure you have:

- **AWS Account**: Active AWS account with appropriate permissions
- **AWS CLI**: Version 2.x installed and configured
- **Terraform**: Version 1.5.0 or higher
- **Docker**: Docker Desktop or Docker Engine
- **Python**: Version 3.11 or higher
- **Git**: For version control

## Initial Setup

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/aws-startup-platform.git
cd aws-startup-platform
```

### 2. Configure AWS Credentials

```bash
aws configure
# Enter your AWS Access Key ID
# Enter your AWS Secret Access Key
# Default region: us-east-1
# Default output format: json
```

### 3. Create Terraform Backend (Conceptual)

```bash
# Create S3 bucket for Terraform state
aws s3 mb s3://aws-startup-terraform-state-dev --region us-east-1

# Enable versioning
aws s3api put-bucket-versioning \
  --bucket aws-startup-terraform-state-dev \
  --versioning-configuration Status=Enabled

# Create DynamoDB table for state locking
aws dynamodb create-table \
  --table-name terraform-state-lock \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1
```

### 4. Initialize Terraform

```bash
cd terraform/environments/dev

# Copy example tfvars
cp terraform.tfvars.example terraform.tfvars

# Edit terraform.tfvars with your values
# IMPORTANT: Change db_master_password!

# Initialize Terraform
terraform init

# Review planned changes
terraform plan

# Apply infrastructure (conceptual - no real deployment)
# terraform apply
```

### 5. Build Docker Images

```bash
# Build API service
cd services/api
docker build -t aws-startup-api:latest .

# Build Worker service
cd ../worker
docker build -t aws-startup-worker:latest .
```

### 6. Set Up Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r services/api/requirements.txt
pip install -r services/worker/requirements.txt
```

## Local Development

### Run API Service Locally

```bash
cd services/api
uvicorn app:app --reload --port 8000
```

Access API documentation at: `http://localhost:8000/api/docs`

### Run Worker Service Locally

```bash
cd services/worker
python handler.py
```

## Verification

### Check Infrastructure Status

```bash
cd terraform/environments/dev
terraform output
```

### Test API Health

```bash
curl http://localhost:8000/health
```

### View Logs

```bash
# API logs
tail -f logs/api.log

# Worker logs
tail -f logs/worker.log
```

## Next Steps

1. Review [Local Development Guide](local-development.md)
2. Understand [Terraform Workflow](terraform-workflow.md)
3. Configure [CI/CD Pipeline](ci-cd-pipeline.md)
4. Read [API Documentation](api-documentation.md)

## Troubleshooting

See [Troubleshooting Guide](troubleshooting.md) for common issues and solutions.

## Important Notes

⚠️ **This is a conceptual project for learning purposes**

- No real AWS resources are deployed
- No AWS costs are incurred
- All infrastructure is designed and modeled conceptually
- Suitable for portfolio demonstration and technical interviews
