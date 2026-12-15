# Values without secrets; safe to version. state_bucket and owner go in
# local.auto.tfvars (ignored by git), see the README.

# 15% of the provider limits (the project uses 30% in total).
deepseek_max_concurrency = 375
openai_max_rpm           = 450
openai_max_tpm           = 150000

webhook_url = "https://example.com/cloud-triage-dev/webhook"

# Plug SNS topics here later; empty = alarms only in CloudWatch.
alarm_actions = []

budget_limit_usd    = 10
budget_alert_emails = []
