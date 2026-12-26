terraform {
  required_version = ">= 1.9"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
  # Remote state so GitHub Actions and your laptop see the same infrastructure.
  # Create the bucket once by hand (versioning on), then `terraform init`.
  backend "s3" {
    bucket = "erp-ask-tfstate" # change: any globally unique bucket name
    key    = "prod/terraform.tfstate"
    region = "ap-south-1"
  }
}

provider "aws" {
  region = var.region
  default_tags { tags = { project = "ask-your-erp" } }
}
