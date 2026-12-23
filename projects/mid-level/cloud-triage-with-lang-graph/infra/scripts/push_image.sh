#!/usr/bin/env bash
# Builds the image and pushes it to cloud-triage-<env>-app, then restarts the
# services so they pull it.
# Usage: infra/scripts/push_image.sh <dev|staging|prod> [tag]
set -euo pipefail

env="${1:?usage: push_image.sh <dev|staging|prod> [tag]}"
tag="${2:-latest}"
case "$env" in dev|staging|prod) ;; *) echo "invalid environment: $env" >&2; exit 1 ;; esac

region="sa-east-1"
root="$(cd "$(dirname "$0")/../.." && pwd)"
account="$(aws sts get-caller-identity --query Account --output text)"
registry="${account}.dkr.ecr.${region}.amazonaws.com"
repo="${registry}/cloud-triage-${env}-app"

aws ecr get-login-password --region "$region" | docker login --username AWS --password-stdin "$registry"
docker build --platform linux/amd64 -t "${repo}:${tag}" "$root"
docker push "${repo}:${tag}"

for service in api worker; do
  aws ecs update-service --region "$region" \
    --cluster "cloud-triage-${env}-cluster" \
    --service "cloud-triage-${env}-${service}" \
    --force-new-deployment --query 'service.serviceName' --output text
done
echo "pushed ${repo}:${tag} and restarted the services"
