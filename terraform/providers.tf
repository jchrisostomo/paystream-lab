# como o provider se conecta (aqui, ao Floci)

provider "aws" {
  region     = "us-east-1"
  access_key = "test"
  secret_key = "test"

  # como não é AWS real precisamos evitar as verificações
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true

  # configuração padrão para o nome do S3 usando "path style"
  s3_use_path_style = true

  endpoints {
    s3       = "http://localhost:4566"
    rds      = "http://localhost:4566"
    kinesis  = "http://localhost:4566"
    firehose = "http://localhost:4566"
    iam      = "http://localhost:4566"
  }
}