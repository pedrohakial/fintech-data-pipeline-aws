output "raw_data_bucket" {
  value       = aws_s3_bucket.raw_data.bucket
  description = "S3 bucket for raw market data"
}

output "processor_queue_url" {
  value       = aws_sqs_queue.processor.url
  description = "SQS FIFO queue URL for processor"
}

output "alerter_queue_url" {
  value       = aws_sqs_queue.alerter.url
  description = "SQS queue URL for alerter"
}

output "metrics_table_name" {
  value       = aws_dynamodb_table.market_metrics.name
  description = "DynamoDB table for processed metrics"
}

output "alerts_topic_arn" {
  value       = aws_sns_topic.market_alerts.arn
  description = "SNS topic ARN for market alerts"
}

output "ingestion_lambda_arn" {
  value = aws_lambda_function.ingestion.arn
}

output "processor_lambda_arn" {
  value = aws_lambda_function.processor.arn
}

output "alerter_lambda_arn" {
  value = aws_lambda_function.alerter.arn
}
