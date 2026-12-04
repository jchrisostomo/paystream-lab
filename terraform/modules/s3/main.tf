# local onde são provisionados os resources

# Estrutura do bloco
# resource "TIPO" "NOME_INTERNO" {
#   argumento = "valor"
# }

# S3 bronze bucket
resource "aws_s3_bucket" "bronze" {
  bucket = "datalake-bronze"
}

# S3 silver bucket
resource "aws_s3_bucket" "silver" {
  bucket = "datalake-silver"
}

# S3 gold bucket
resource "aws_s3_bucket" "gold" {
  bucket = "datalake-gold"
}
