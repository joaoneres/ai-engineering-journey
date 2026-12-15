# Secrets of this environment. No recovery window, so destroy is clean.

# Access key (X-API-Key). Generated here; the value is also in the Terraform
# state, which is why the state bucket is private and encrypted.
# Stored as JSON so a manual rotation can keep the previous key for a while:
#   {"current": "...", "previous": ""}
resource "random_password" "api_key" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "api_key" {
  name                    = "${local.name}-api-key"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "api_key" {
  secret_id     = aws_secretsmanager_secret.api_key.id
  secret_string = jsonencode({ current = random_password.api_key.result, previous = "" })
  # Rotation is done by command (infra/scripts/rotate_api_key.sh), not here.
  lifecycle {
    ignore_changes = [secret_string]
  }
}

# Signs the webhook body (HMAC). Separate from the access key.
resource "random_password" "webhook_hmac" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "webhook_hmac" {
  name                    = "${local.name}-webhook-hmac"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "webhook_hmac" {
  secret_id     = aws_secretsmanager_secret.webhook_hmac.id
  secret_string = random_password.webhook_hmac.result
}

resource "random_password" "db" {
  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "db_password" {
  name                    = "${local.name}-db-password"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id     = aws_secretsmanager_secret.db_password.id
  secret_string = random_password.db.result
}

# Model provider keys: created EMPTY. Paste each value by hand after apply
# (README, "Chaves dos modelos"); they never pass through Git or the state.
resource "aws_secretsmanager_secret" "deepseek_key" {
  name                    = "${local.name}-deepseek-key"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret" "openai_key" {
  name                    = "${local.name}-openai-key"
  recovery_window_in_days = 0
}

# Webhook destination: a plain parameter, not a secret.
resource "aws_ssm_parameter" "webhook_url" {
  name  = "${local.name}-webhook-url"
  type  = "String"
  value = var.webhook_url
}
