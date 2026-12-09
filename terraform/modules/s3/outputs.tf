# saídas do módulo S3: nomes dos buckets do datalake

output "bronze_bucket_name" { # nome da saída (você escolhe)
  description = "Retorna o nome do bucket bronze (raw data)"
  value       = aws_s3_bucket.bronze.bucket # o valor devolvido
}

output "bronze_bucket_arn" {
  value = aws_s3_bucket.bronze.arn
}

output "silver_bucket_name" {
  description = "Retorna o nome do bucket silver (clean data)"
  value       = aws_s3_bucket.silver.bucket
}

output "gold_bucket_name" {
  description = "Retorna o nome do bucket gold (metrics)"
  value       = aws_s3_bucket.gold.bucket
}
