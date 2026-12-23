#!/usr/bin/env bash
# Manual rotation of the X-API-Key of one environment.
#
#   start  - new key becomes "current", the old one moves to "previous";
#            both are accepted. Restarts the API. Hand the new key to the clients.
#   finish - clears "previous" (the old key stops working). Restarts the API.
#
# The key itself is never printed. Read it with:
#   aws secretsmanager get-secret-value --secret-id cloud-triage-<env>-api-key \
#     --query SecretString --output text | python3 -c 'import json,sys; print(json.load(sys.stdin)["current"])'
#
# Usage: infra/scripts/rotate_api_key.sh <dev|staging|prod> <start|finish>
set -euo pipefail

env="${1:?usage: rotate_api_key.sh <dev|staging|prod> <start|finish>}"
step="${2:?usage: rotate_api_key.sh <dev|staging|prod> <start|finish>}"
case "$env" in dev|staging|prod) ;; *) echo "invalid environment: $env" >&2; exit 1 ;; esac

region="sa-east-1"
secret="cloud-triage-${env}-api-key"
current_json="$(aws secretsmanager get-secret-value --region "$region" --secret-id "$secret" --query SecretString --output text)"

case "$step" in
  start)
    new_json="$(CURRENT="$current_json" python3 -c '
import json, os, secrets
old = json.loads(os.environ["CURRENT"])
print(json.dumps({"current": secrets.token_urlsafe(36), "previous": old["current"]}))
')"
    ;;
  finish)
    new_json="$(CURRENT="$current_json" python3 -c '
import json, os
old = json.loads(os.environ["CURRENT"])
print(json.dumps({"current": old["current"], "previous": ""}))
')"
    ;;
  *) echo "invalid step: $step" >&2; exit 1 ;;
esac

# Through a private temp file, so the key never shows in the process list.
umask 077
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
printf '%s' "$new_json" > "$tmp"
aws secretsmanager put-secret-value --region "$region" --secret-id "$secret" \
  --secret-string "file://$tmp" --query VersionId --output text >/dev/null

# ECS reads secrets only when a task starts.
for service in api worker; do
  aws ecs update-service --region "$region" \
    --cluster "cloud-triage-${env}-cluster" \
    --service "cloud-triage-${env}-${service}" \
    --force-new-deployment --query 'service.serviceName' --output text
done
echo "rotation step '${step}' applied to ${secret}"
