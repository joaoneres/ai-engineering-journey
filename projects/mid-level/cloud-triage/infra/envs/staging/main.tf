# Environment staging. Apply after infra/network; destroy before it.

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.0, < 7.0"
    }
  }
  # bucket comes from infra/backend.hcl (it carries the account id)
  backend "s3" {
    key          = "staging/terraform.tfstate"
    region       = "sa-east-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      project     = "cloud-triage"
      environment = "staging"
      owner       = var.owner
    }
  }
}

data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = var.state_bucket
    key    = "network/terraform.tfstate"
    region = "sa-east-1"
  }
}

module "environment" {
  source = "../../modules/environment"

  environment        = "staging"
  region             = var.region
  owner              = var.owner
  vpc_id             = data.terraform_remote_state.network.outputs.vpc_id
  vpc_cidr           = data.terraform_remote_state.network.outputs.vpc_cidr
  public_subnet_ids  = data.terraform_remote_state.network.outputs.public_subnet_ids["staging"]
  private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids["staging"]

  image_tag       = var.image_tag
  webhook_url     = var.webhook_url
  certificate_arn = var.certificate_arn

  deepseek_max_concurrency = var.deepseek_max_concurrency
  openai_max_rpm           = var.openai_max_rpm
  openai_max_tpm           = var.openai_max_tpm

  alarm_actions       = var.alarm_actions
  budget_limit_usd    = var.budget_limit_usd
  budget_alert_emails = var.budget_alert_emails
}

output "api_url" { value = module.environment.api_url }
output "ecr_repository_url" { value = module.environment.ecr_repository_url }
output "cluster_name" { value = module.environment.cluster_name }
output "api_service_name" { value = module.environment.api_service_name }
output "worker_service_name" { value = module.environment.worker_service_name }
output "api_key_secret_name" { value = module.environment.api_key_secret_name }
output "deepseek_secret_name" { value = module.environment.deepseek_secret_name }
output "openai_secret_name" { value = module.environment.openai_secret_name }
output "dashboard_name" { value = module.environment.dashboard_name }
