output "api_url" {
  value = var.certificate_arn == "" ? "http://${aws_lb.api.dns_name}" : "https://${aws_lb.api.dns_name}"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "api_service_name" {
  value = aws_ecs_service.api.name
}

output "worker_service_name" {
  value = aws_ecs_service.worker.name
}

output "api_key_secret_name" {
  value       = aws_secretsmanager_secret.api_key.name
  description = "Read the key with: aws secretsmanager get-secret-value --secret-id <this>"
}

output "deepseek_secret_name" {
  value       = aws_secretsmanager_secret.deepseek_key.name
  description = "Created empty: paste the DeepSeek key here."
}

output "openai_secret_name" {
  value       = aws_secretsmanager_secret.openai_key.name
  description = "Created empty: paste the OpenAI key here."
}

output "queue_url" {
  value = aws_sqs_queue.main.url
}

output "dashboard_name" {
  value = aws_cloudwatch_dashboard.main.dashboard_name
}
