variable "aws_region" {
  type        = string
  description = "AWS region to deploy resources"
  default     = "us-east-1"
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, staging, prod)"
  default     = "dev"
}

variable "project_name" {
  type        = string
  description = "Project name prefix for all resources"
  default     = "fintech-pipeline"
}

variable "alert_email" {
  type        = string
  description = "Email address to receive market alerts"
  default     = ""
}

variable "lambda_memory_mb" {
  type        = number
  description = "Memory allocated to each Lambda (MB)"
  default     = 512
}

variable "lambda_timeout_s" {
  type        = number
  description = "Lambda execution timeout (seconds)"
  default     = 60
}

variable "rsi_overbought" {
  type        = number
  description = "RSI threshold for overbought alert"
  default     = 70
}

variable "rsi_oversold" {
  type        = number
  description = "RSI threshold for oversold alert"
  default     = 30
}

variable "volatility_threshold" {
  type        = number
  description = "Annualised volatility threshold for alert"
  default     = 0.4
}
