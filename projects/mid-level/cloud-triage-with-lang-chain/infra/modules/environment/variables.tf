variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

variable "region" {
  type    = string
  default = "sa-east-1"
}

variable "vpc_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "image_tag" {
  type        = string
  description = "Tag of the image pushed to cloud-triage-<env>-app."
  default     = "latest"
}

variable "webhook_url" {
  type        = string
  description = "Destination of the results (https). Stored in the SSM Parameter Store."
  validation {
    condition     = startswith(var.webhook_url, "https://")
    error_message = "webhook_url must use https."
  }
}

variable "certificate_arn" {
  type        = string
  default     = ""
  description = "ACM certificate for HTTPS on the load balancer. Empty = HTTP only (the key then travels unencrypted)."
}

# Smallest resources everywhere (decision of 11/12/2026).
variable "task_cpu" {
  type    = number
  default = 256
}

variable "task_memory" {
  type    = number
  default = 512
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "cache_node_type" {
  type    = string
  default = "cache.t4g.micro"
}

variable "min_tasks" {
  type    = number
  default = 1
}

variable "max_tasks" {
  type    = number
  default = 2
}

variable "api_cpu_target" {
  type        = number
  default     = 60
  description = "API scales out above this average CPU (%)."
}

variable "worker_backlog_target" {
  type        = number
  default     = 10
  description = "Worker scales out when more messages than this wait in the queue."
}

# 30% of the provider limits, split dev 15%, staging 10%, prod 5%.
variable "deepseek_max_concurrency" {
  type = number
}

variable "openai_max_rpm" {
  type = number
}

variable "openai_max_tpm" {
  type = number
}

variable "api_rate_limit_per_minute" {
  type    = number
  default = 60
}

variable "worker_concurrency" {
  type    = number
  default = 4
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "alarm_actions" {
  type        = list(string)
  default     = []
  description = "SNS topic ARNs for the alarms. Empty on purpose: plug a topic here later."
}

variable "budget_limit_usd" {
  type    = number
  default = 10
}

variable "budget_alert_emails" {
  type        = list(string)
  default     = []
  description = "E-mails for the budget alert. Empty = the budget exists but notifies no one."
}

variable "owner" {
  type = string
}
