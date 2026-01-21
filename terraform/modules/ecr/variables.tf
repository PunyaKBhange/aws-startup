variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "ci_cd_role_arns" {
  description = "List of IAM role ARNs for CI/CD access"
  type        = list(string)
  default     = []
}
