resource "aws_kinesis_stream" "cdc" {
  name             = "paystream-cdc"
  shard_count      = 1  # número de shards (um shard suporta até 1000 registros por segundo na entrada)
  retention_period = 24 # período de retenção em horas (padrão é 24 horas, máximo é 168 horas)
}
