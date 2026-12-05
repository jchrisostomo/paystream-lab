# provisionamento do rds postgresql

resource "aws_db_instance" "postgres" {
  instance_class    = "db.t3.micro" # tamanho da máquina
  allocated_storage = 20            # disco em GB
  identifier        = "paystream-postgres"
  engine            = "postgres"

  db_name  = "paystream"
  username = "paystream"
  password = var.db_password

  skip_final_snapshot = true
}
