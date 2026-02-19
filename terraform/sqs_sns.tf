# ── SQS: Processor queue (FIFO for ordered processing) ────────────────────
resource "aws_sqs_queue" "processor_dlq" {
  name                      = "${var.project_name}-processor-dlq-${var.environment}.fifo"
  fifo_queue                = true
  message_retention_seconds = 1209600  # 14 days
}

resource "aws_sqs_queue" "processor" {
  name                        = "${var.project_name}-processor-${var.environment}.fifo"
  fifo_queue                  = true
  content_based_deduplication = true
  visibility_timeout_seconds  = 90
  message_retention_seconds   = 86400  # 1 day

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.processor_dlq.arn
    maxReceiveCount     = 3
  })
}

# ── SQS: Alerter queue (standard) ─────────────────────────────────────────
resource "aws_sqs_queue" "alerter_dlq" {
  name                      = "${var.project_name}-alerter-dlq-${var.environment}"
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "alerter" {
  name                       = "${var.project_name}-alerter-${var.environment}"
  visibility_timeout_seconds = 60
  message_retention_seconds  = 86400

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.alerter_dlq.arn
    maxReceiveCount     = 3
  })
}

# ── SNS: Market alerts topic ───────────────────────────────────────────────
resource "aws_sns_topic" "market_alerts" {
  name = "${var.project_name}-alerts-${var.environment}"
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.market_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Allow processor queue to receive from ingestion Lambda
resource "aws_sqs_queue_policy" "processor" {
  queue_url = aws_sqs_queue.processor.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.processor.arn
    }]
  })
}
