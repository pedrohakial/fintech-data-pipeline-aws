# ── CloudWatch Log Groups ─────────────────────────────────────────────────
resource "aws_cloudwatch_log_group" "ingestion" {
  name              = "/aws/lambda/${aws_lambda_function.ingestion.function_name}"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "processor" {
  name              = "/aws/lambda/${aws_lambda_function.processor.function_name}"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "alerter" {
  name              = "/aws/lambda/${aws_lambda_function.alerter.function_name}"
  retention_in_days = 30
}

# ── CloudWatch Alarms ─────────────────────────────────────────────────────
resource "aws_cloudwatch_metric_alarm" "ingestion_errors" {
  alarm_name          = "${var.project_name}-ingestion-errors-${var.environment}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 60
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_description   = "Ingestion Lambda errors"
  alarm_actions       = [aws_sns_topic.market_alerts.arn]

  dimensions = {
    FunctionName = aws_lambda_function.ingestion.function_name
  }
}

resource "aws_cloudwatch_metric_alarm" "processor_dlq_depth" {
  alarm_name          = "${var.project_name}-processor-dlq-depth-${var.environment}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ApproximateNumberOfMessagesVisible"
  namespace           = "AWS/SQS"
  period              = 60
  statistic           = "Maximum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_description   = "Messages landed in processor DLQ"
  alarm_actions       = [aws_sns_topic.market_alerts.arn]

  dimensions = {
    QueueName = aws_sqs_queue.processor_dlq.name
  }
}

resource "aws_cloudwatch_dashboard" "pipeline" {
  dashboard_name = "${var.project_name}-${var.environment}"
  dashboard_body = jsonencode({
    widgets = [
      {
        type       = "metric"
        properties = {
          title   = "Lambda Invocations"
          period  = 60
          metrics = [
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.ingestion.function_name],
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.processor.function_name],
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.alerter.function_name],
          ]
        }
      },
      {
        type       = "metric"
        properties = {
          title   = "Lambda Errors"
          period  = 60
          metrics = [
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.ingestion.function_name],
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.processor.function_name],
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.alerter.function_name],
          ]
        }
      },
      {
        type       = "metric"
        properties = {
          title   = "SQS Queue Depth"
          period  = 60
          metrics = [
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.processor.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.alerter.name],
          ]
        }
      },
    ]
  })
}
