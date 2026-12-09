# S3 buckets

module "s3" {
  source = "./modules/s3"
}

output "bronze_bucket_name" {
  value = module.s3.bronze_bucket_name
}

output "silver_bucket_name" {
  value = module.s3.silver_bucket_name
}

output "gold_bucket_name" {
  value = module.s3.gold_bucket_name
}

# RDS postgres

module "rds" {
  source      = "./modules/rds"
  db_password = var.db_password
}

output "db_address" {
  value = module.rds.db_address
}

output "db_port" {
  value = module.rds.db_port
}

# Kinesis

module "kinesis" {
  source = "./modules/kinesis"
}

output "kinesis_stream_name" {
  value = module.kinesis.stream_name
}

# FIrehose

module "firehose" {
  source             = "./modules/firehose"
  kinesis_stream_arn = module.kinesis.stream_arn
  bronze_bucket_arn  = module.s3.bronze_bucket_arn
}
