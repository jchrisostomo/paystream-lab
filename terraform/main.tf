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
