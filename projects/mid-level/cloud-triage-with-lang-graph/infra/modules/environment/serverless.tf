# cloud-triage-<env>-sanitizer: validation, masking and answer post-processing,
# apart from the main compute. The package is the pure-Python domain plus the
# handler; it needs no third-party library.

data "archive_file" "sanitizer" {
  type        = "zip"
  output_path = "${path.root}/build/sanitizer-${var.environment}.zip"

  source {
    filename = "interfaces/serverless/handler.py"
    content  = file("${path.module}/../../../source/interfaces/serverless/handler.py")
  }

  dynamic "source" {
    for_each = fileset("${path.module}/../../../source/domain", "*.py")
    content {
      filename = "domain/${source.value}"
      content  = file("${path.module}/../../../source/domain/${source.value}")
    }
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "sanitizer" {
  name               = "${local.name}-sanitizer-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "sanitizer_logs" {
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.sanitizer.arn}:*"]
  }
}

resource "aws_iam_role_policy" "sanitizer_logs" {
  name   = "${local.name}-sanitizer-logs"
  role   = aws_iam_role.sanitizer.id
  policy = data.aws_iam_policy_document.sanitizer_logs.json
}

resource "aws_cloudwatch_log_group" "sanitizer" {
  name              = "/aws/lambda/${local.name}-sanitizer"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "sanitizer" {
  function_name    = "${local.name}-sanitizer"
  role             = aws_iam_role.sanitizer.arn
  runtime          = "python3.13"
  handler          = "interfaces.serverless.handler.handler"
  filename         = data.archive_file.sanitizer.output_path
  source_code_hash = data.archive_file.sanitizer.output_base64sha256
  memory_size      = 128
  timeout          = 5
  architectures    = ["arm64"]
  depends_on       = [aws_cloudwatch_log_group.sanitizer, aws_iam_role_policy.sanitizer_logs]
}
