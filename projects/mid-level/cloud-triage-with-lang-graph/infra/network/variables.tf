variable "region" {
  type    = string
  default = "sa-east-1"
}

variable "owner" {
  type        = string
  description = "Who answers for the resources (tag owner)."
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}
