terraform {
  required_version = ">= 1.7"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    # Configure via -backend-config or environment variables
    # bucket = "your-tfstate-bucket"
    # key    = "fintech-pipeline/terraform.tfstate"
    # region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "fintech-data-pipeline"
      ManagedBy   = "terraform"
      Environment = var.environment
    }
  }
}
