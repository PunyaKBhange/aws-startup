provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "aws-startup-platform"
      ManagedBy   = "terraform"
      Environment = var.environment
      Repository  = "github.com/yourusername/aws-startup-platform"
    }
  }
}
