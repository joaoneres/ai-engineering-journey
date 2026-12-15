# One VPC shared by dev, staging and prod (decision of 15/12/2026), with
# separate subnets per environment and a single NAT Gateway.
# Created before the environments and destroyed after them.
#
# For a real project the recommendation is one AWS account per environment,
# or at least one VPC per environment.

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
    key          = "network/terraform.tfstate"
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
      environment = "network"
      owner       = var.owner
    }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  azs = slice(data.aws_availability_zones.available.names, 0, 2)
  # Each environment gets a /20 block: two public and two private /24 subnets.
  env_index = { dev = 1, staging = 2, prod = 3 }
  subnets = merge([
    for env, index in local.env_index : {
      for pair in setproduct(["public", "private"], [0, 1]) :
      "${env}-${pair[0]}-${pair[1]}" => {
        env    = env
        kind   = pair[0]
        az     = local.azs[pair[1]]
        cidr   = cidrsubnet(var.vpc_cidr, 8, index * 16 + (pair[0] == "public" ? 0 : 8) + pair[1])
        public = pair[0] == "public"
      }
    }
  ]...)
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "cloud-triage-network-vpc" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "cloud-triage-network-igw" }
}

# Shared public subnet that holds the NAT Gateway.
resource "aws_subnet" "nat" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 0)
  availability_zone       = local.azs[0]
  map_public_ip_on_launch = false
  tags                    = { Name = "cloud-triage-network-nat-subnet" }
}

resource "aws_subnet" "env" {
  for_each                = local.subnets
  vpc_id                  = aws_vpc.main.id
  cidr_block              = each.value.cidr
  availability_zone       = each.value.az
  map_public_ip_on_launch = false
  tags = {
    Name        = "cloud-triage-${each.value.env}-${each.value.kind}-subnet-${substr(each.value.az, -1, 1)}"
    environment = each.value.env
  }
}

resource "aws_eip" "nat" {
  domain = "vpc"
  tags   = { Name = "cloud-triage-network-nat-eip" }
}

resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.nat.id
  tags          = { Name = "cloud-triage-network-nat" }
  depends_on    = [aws_internet_gateway.main]
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
  tags = { Name = "cloud-triage-network-public-rt" }
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }
  tags = { Name = "cloud-triage-network-private-rt" }
}

resource "aws_route_table_association" "nat" {
  subnet_id      = aws_subnet.nat.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "env" {
  for_each       = local.subnets
  subnet_id      = aws_subnet.env[each.key].id
  route_table_id = each.value.public ? aws_route_table.public.id : aws_route_table.private.id
}
