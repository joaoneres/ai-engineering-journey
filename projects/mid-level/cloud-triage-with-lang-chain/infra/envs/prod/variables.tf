variable "region" {
  type    = string
  default = "sa-east-1"
}

variable "state_bucket" {
  type        = string
  description = "cloud-triage-tfstate-<account id>, the same bucket as backend.hcl."
}

variable "owner" {
  type = string
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "webhook_url" {
  type = string
}

variable "certificate_arn" {
  type    = string
  default = ""
}

variable "deepseek_max_concurrency" {
  type = number
}

variable "openai_max_rpm" {
  type = number
}

variable "openai_max_tpm" {
  type = number
}

variable "alarm_actions" {
  type    = list(string)
  default = []
}

variable "budget_limit_usd" {
  type    = number
  default = 10
}

variable "budget_alert_emails" {
  type    = list(string)
  default = []
}
