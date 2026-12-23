output "vpc_id" {
  value = aws_vpc.main.id
}

output "vpc_cidr" {
  value = aws_vpc.main.cidr_block
}

output "public_subnet_ids" {
  description = "Public subnets of each environment (for its load balancer)."
  value = {
    for env in ["dev", "staging", "prod"] :
    env => [for key, subnet in aws_subnet.env : subnet.id if startswith(key, "${env}-public-")]
  }
}

output "private_subnet_ids" {
  description = "Private subnets of each environment (app, database, cache)."
  value = {
    for env in ["dev", "staging", "prod"] :
    env => [for key, subnet in aws_subnet.env : subnet.id if startswith(key, "${env}-private-")]
  }
}
