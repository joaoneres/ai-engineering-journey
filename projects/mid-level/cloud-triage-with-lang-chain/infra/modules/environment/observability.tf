# Metrics come from the JSON logs (metric filters), so the app needs no
# CloudWatch SDK. Alarms stay in CloudWatch: alarm_actions is empty until an
# SNS topic is plugged in.

locals {
  metric_namespace = "CloudTriage/${var.environment}"

  # name => [log group, filter pattern, value]
  log_metrics = {
    AuthRejected      = [aws_cloudwatch_log_group.api.name, "{ $.event = \"auth_rejected\" }", "1"]
    WebhookExhausted  = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"webhook_exhausted\" }", "1"]
    WebhookDelivered  = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"webhook_delivered\" }", "1"]
    RequestsReceived  = [aws_cloudwatch_log_group.api.name, "{ $.event = \"request_received\" }", "1"]
    RequestsDone      = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"request_done\" }", "1"]
    RequestErrors     = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"request_error\" }", "1"]
    InferenceCalls    = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" }", "1"]
    InputTokens       = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" }", "$.input_tokens"]
    OutputTokens      = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" }", "$.output_tokens"]
    EstimatedCostUsd  = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" }", "$.estimated_cost"]
    InferenceLatency  = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" }", "$.latency_ms"]
    InferenceFailures = [aws_cloudwatch_log_group.worker.name, "{ $.event = \"inference_completed\" && $.status = \"failed\" }", "1"]
    AppErrors         = [aws_cloudwatch_log_group.worker.name, "{ $.level = \"ERROR\" }", "1"]
  }
}

resource "aws_cloudwatch_log_metric_filter" "metrics" {
  for_each       = local.log_metrics
  name           = "${local.name}-${lower(each.key)}"
  log_group_name = each.value[0]
  pattern        = each.value[1]
  metric_transformation {
    name      = each.key
    namespace = local.metric_namespace
    value     = each.value[2]
    unit      = "None"
  }
}

resource "aws_cloudwatch_log_metric_filter" "api_errors" {
  name           = "${local.name}-api-errors"
  log_group_name = aws_cloudwatch_log_group.api.name
  pattern        = "{ $.level = \"ERROR\" }"
  metric_transformation {
    name      = "ApiErrors"
    namespace = local.metric_namespace
    value     = "1"
  }
}

# Someone trying keys: 10 or more rejections in 5 minutes.
resource "aws_cloudwatch_metric_alarm" "auth_rejected" {
  alarm_name          = "${local.name}-auth-rejected"
  alarm_description   = "10+ requests without a valid X-API-Key in 5 minutes."
  namespace           = local.metric_namespace
  metric_name         = "AuthRejected"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 10
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = var.alarm_actions
  ok_actions          = var.alarm_actions
  depends_on          = [aws_cloudwatch_log_metric_filter.metrics]
}

# A result never reached the destination after 5 attempts.
resource "aws_cloudwatch_metric_alarm" "webhook_exhausted" {
  alarm_name          = "${local.name}-webhook-exhausted"
  alarm_description   = "A webhook delivery ran out of attempts. Check the destination and use the manual retry."
  namespace           = local.metric_namespace
  metric_name         = "WebhookExhausted"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = var.alarm_actions
  ok_actions          = var.alarm_actions
  depends_on          = [aws_cloudwatch_log_metric_filter.metrics]
}

# Messages that failed every receive.
resource "aws_cloudwatch_metric_alarm" "dlq_not_empty" {
  alarm_name          = "${local.name}-dlq-not-empty"
  alarm_description   = "Messages reached ${aws_sqs_queue.dlq.name}."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.dlq.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = var.alarm_actions
  ok_actions          = var.alarm_actions
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "${local.name}-dashboard"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title   = "Requests", region = var.region, stat = "Sum", period = 300
          metrics = [for m in ["RequestsReceived", "RequestsDone", "RequestErrors"] : [local.metric_namespace, m]]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title   = "Tokens", region = var.region, stat = "Sum", period = 300
          metrics = [[local.metric_namespace, "InputTokens"], [local.metric_namespace, "OutputTokens"]]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 8, height = 6
        properties = {
          title   = "Estimated cost (USD)", region = var.region, stat = "Sum", period = 3600
          metrics = [[local.metric_namespace, "EstimatedCostUsd"]]
        }
      },
      {
        type = "metric", x = 8, y = 6, width = 8, height = 6
        properties = {
          title = "Model latency (ms)", region = var.region, period = 300
          metrics = [
            [local.metric_namespace, "InferenceLatency", { stat = "Average" }],
            [local.metric_namespace, "InferenceLatency", { stat = "p95" }],
          ]
        }
      },
      {
        type = "metric", x = 16, y = 6, width = 8, height = 6
        properties = {
          title   = "Failures", region = var.region, stat = "Sum", period = 300
          metrics = [for m in ["InferenceFailures", "AppErrors", "ApiErrors", "AuthRejected", "WebhookExhausted"] : [local.metric_namespace, m]]
        }
      },
      {
        type = "metric", x = 0, y = 12, width = 12, height = 6
        properties = {
          title = "Queue", region = var.region, stat = "Maximum", period = 60
          metrics = [
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.main.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.dlq.name],
          ]
        }
      },
      {
        type = "metric", x = 12, y = 12, width = 12, height = 6
        properties = {
          title = "CPU (%)", region = var.region, stat = "Average", period = 60
          metrics = [
            ["AWS/ECS", "CPUUtilization", "ClusterName", aws_ecs_cluster.main.name, "ServiceName", aws_ecs_service.api.name],
            ["AWS/ECS", "CPUUtilization", "ClusterName", aws_ecs_cluster.main.name, "ServiceName", aws_ecs_service.worker.name],
          ]
        }
      },
    ]
  })
}

# Cost per environment, filtered by the environment tag set by default_tags.
# Activate the "environment" cost allocation tag in Billing once, or the
# filter has nothing to match.
resource "aws_budgets_budget" "main" {
  name         = "${local.name}-budget"
  budget_type  = "COST"
  limit_amount = tostring(var.budget_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = [format("user:environment$%s", var.environment)]
  }

  dynamic "notification" {
    for_each = length(var.budget_alert_emails) > 0 ? [80, 100] : []
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = var.budget_alert_emails
    }
  }
}
