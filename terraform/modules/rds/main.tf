# provisionamento do rds postgresql

# configurações do Postgres

resource "aws_db_parameter_group" "postgres" {
  name   = "paystream-postgres16"
  family = "postgres16"

  parameter {
    name         = "rds.logical_replication"
    value        = "1" # habilita wal_level = logical, necessário para CDC
    apply_method = "pending-reboot"
  }
}

resource "aws_db_instance" "postgres" {
  instance_class    = "db.t3.micro" # tamanho da máquina
  allocated_storage = 20            # disco em GB
  identifier        = "paystream-postgres"
  engine            = "postgres"
  engine_version    = "16" # trava a versão principal; combina com a family postgres16

  db_name  = "paystream"
  username = "paystream"
  password = var.db_password

  parameter_group_name = aws_db_parameter_group.postgres.name # usa o grupo acima
  apply_immediately    = true

  skip_final_snapshot = true
}

