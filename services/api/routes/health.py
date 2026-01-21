# Health Check Routes
# Provides health and readiness endpoints for load balancer

from fastapi import APIRouter, status
from pydantic import BaseModel
import logging
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)
router = APIRouter()

class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    checks: dict

@router.get("", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check():
    """
    Basic health check endpoint for ALB health checks.
    Returns 200 if service is running.
    """
    from services.common.config import get_settings
    settings = get_settings()
    
    return HealthResponse(
        status="healthy",
        service="api",
        environment=settings.environment,
        checks={
            "api": "ok"
        }
    )

@router.get("/ready", response_model=HealthResponse)
async def readiness_check():
    """
    Readiness check that verifies dependencies.
    Checks connectivity to DynamoDB, S3, etc.
    """
    from services.common.config import get_settings
    settings = get_settings()
    
    checks = {
        "api": "ok",
        "dynamodb": "unknown",
        "s3": "unknown",
    }
    
    # Check DynamoDB connectivity (conceptual)
    try:
        dynamodb = boto3.resource('dynamodb', region_name=settings.aws_region)
        # Attempt to describe a table
        table = dynamodb.Table(f"{settings.project_name}-users-{settings.environment}")
        table.table_status  # This will raise an exception if table doesn't exist
        checks["dynamodb"] = "ok"
    except Exception as e:
        logger.warning(f"DynamoDB check failed: {e}")
        checks["dynamodb"] = "degraded"
    
    # Check S3 connectivity (conceptual)
    try:
        s3 = boto3.client('s3', region_name=settings.aws_region)
        s3.head_bucket(Bucket=f"{settings.project_name}-app-data-{settings.environment}")
        checks["s3"] = "ok"
    except Exception as e:
        logger.warning(f"S3 check failed: {e}")
        checks["s3"] = "degraded"
    
    # Determine overall status
    overall_status = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"
    
    return HealthResponse(
        status=overall_status,
        service="api",
        environment=settings.environment,
        checks=checks
    )

@router.get("/live", status_code=status.HTTP_200_OK)
async def liveness_check():
    """
    Liveness check for Kubernetes-style probes.
    Returns 200 if process is alive.
    """
    return {"status": "alive"}
