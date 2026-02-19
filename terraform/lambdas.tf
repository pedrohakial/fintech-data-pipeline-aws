# ── Lambda packaging (local zip) ──────────────────────────────────────────
locals {
  lambda_common_env = {
    PYTHONPATH              = "/var/task"
    METRICS_DYNAMODB_TABLE  = aws_dynamodb_table.market_metrics.name
    PROCESSOR_QUEUE_URL     = aws_sqs_queue.processor.url
    ALERTER_QUEUE_URL       = aws_sqs_queue.alerter.url
    ALERTS_TOPIC_ARN        = aws_sns_topic.market_alerts.arn
    RSI_OVERBOUGHT          = tostring(var.rsi_overbought)
    RSI_OVERSOLD            = tostring(var.rsi_oversold)
    VOLATILITY_THRESHOLD    = tostring(var.volatility_threshold)
    INGESTION_BATCH_SIZE    = "500"
  }
}

data "archive_file" "ingestion" {
  type        = "zip"
  output_path = "${path.module}/../.build/ingestion.zip"
  source_dir  = "${path.module}/.."
  excludes    = ["terraform", "tests", ".build", ".github", "sample_data", "__pycache__", "*.pyc"]
}

data "archive_file" "processor" {
  type        = "zip"
  output_path = "${path.module}/../.build/processor.zip"
  source_dir  = "${path.module}/.."
  excludes    = ["terraform", "tests", ".build", ".github", "sample_data", "__pycache__", "*.pyc"]
}

data "archive_file" "alerter" {
  type        = "zip"
  output_path = "${path.module}/../.build/alerter.zip"
  source_dir  = "${path.module}/.."
  excludes    = ["terraform", "tests", ".build", ".github", "sample_data", "__pycache__", "*.pyc"]
}

# ── Lambda: Ingestion ──────────────────────────────────────────────────────
resource "aws_lambda_function" "ingestion" {
  function_name    = "${var.project_name}-ingestion-${var.environment}"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "lambdas/ingestion/handler.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.ingestion.output_path
  source_code_hash = data.archive_file.ingestion.output_base64sha256
  memory_size      = var.lambda_memory_mb
  timeout          = var.lambda_timeout_s

  environment { variables = local.lambda_common_env }

  tracing_config { mode = "Active" }

  layers = [aws_lambda_layer_version.deps.arn]
}

resource "aws_lambda_permission" "s3_invoke_ingestion" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ingestion.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.raw_data.arn
}

# ── Lambda: Processor ──────────────────────────────────────────────────────
resource "aws_lambda_function" "processor" {
  function_name    = "${var.project_name}-processor-${var.environment}"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "lambdas/processor/handler.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.processor.output_path
  source_code_hash = data.archive_file.processor.output_base64sha256
  memory_size      = var.lambda_memory_mb
  timeout          = var.lambda_timeout_s

  environment { variables = local.lambda_common_env }
  tracing_config { mode = "Active" }
  layers = [aws_lambda_layer_version.deps.arn]
}

resource "aws_lambda_event_source_mapping" "processor_sqs" {
  event_source_arn = aws_sqs_queue.processor.arn
  function_name    = aws_lambda_function.processor.arn
  batch_size       = 1
}

# ── Lambda: Alerter ────────────────────────────────────────────────────────
resource "aws_lambda_function" "alerter" {
  function_name    = "${var.project_name}-alerter-${var.environment}"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "lambdas/alerter/handler.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.alerter.output_path
  source_code_hash = data.archive_file.alerter.output_base64sha256
  memory_size      = 256
  timeout          = 30

  environment { variables = local.lambda_common_env }
  tracing_config { mode = "Active" }
}

resource "aws_lambda_event_source_mapping" "alerter_sqs" {
  event_source_arn = aws_sqs_queue.alerter.arn
  function_name    = aws_lambda_function.alerter.arn
  batch_size       = 10
}

# ── Lambda Layer (pandas + numpy + boto3) ─────────────────────────────────
# In production, build the layer with:
#   pip install -r lambdas/ingestion/requirements.txt -t layer/python/
#   zip -r deps-layer.zip layer/
resource "aws_lambda_layer_version" "deps" {
  layer_name          = "${var.project_name}-deps-${var.environment}"
  filename            = "${path.module}/../.build/deps-layer.zip"
  compatible_runtimes = ["python3.12"]
  description         = "pandas, numpy, boto3"

  lifecycle {
    create_before_destroy = true
  }
}
