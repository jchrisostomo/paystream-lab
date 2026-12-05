# Configuração de outputs do RDS
# endereço e porta do banco de dados provisionado

output "db_address" {
  value = aws_db_instance.postgres.address
}

output "db_port" {
  value = aws_db_instance.postgres.port
}
