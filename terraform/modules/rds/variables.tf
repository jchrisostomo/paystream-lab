# configuração de variáveis do RDS

variable "db_password" {
  type      = string
  sensitive = true # esconde o valor na saída do plan
}
