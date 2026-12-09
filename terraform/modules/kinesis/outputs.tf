output "stream_name" {
  description = "Nome do stream do Kinesis"
  value       = aws_kinesis_stream.cdc.name
}

output "stream_arn" {
  description = "ARN do stream do Kinesis (usado pelo Firehose)"
  value       = aws_kinesis_stream.cdc.arn
}
