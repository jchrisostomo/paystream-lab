# paystream-lab

Pipeline de dados orientado a eventos, de ponta a ponta, sobre pagamentos instantâneos sintéticos. Projeto de portfólio de engenharia de dados que roda 100% local, sobre uma AWS emulada.

## Como funciona

```
Simulador -> Postgres -> Produtor -> Kinesis -> Consumidor -> S3 (bronze) -> dbt (silver e gold) -> Metabase
```

- **Origem:** um simulador grava pagamentos e seus eventos no Postgres.
- **Streaming:** um produtor publica os eventos no Kinesis e um consumidor os grava crus no S3.
- **Transformação:** o dbt organiza em silver (eventos deduplicados e ordenados) e gold (métricas).
- **Consumo:** dashboards no Metabase.
- **Infraestrutura:** toda a AWS é criada com Terraform.

## Pré-requisito

Este projeto usa a AWS local do [data-lab](https://github.com/jchrisostomo/data-lab), que precisa estar rodando em `http://localhost:4566`.

## Stack

...

## Referências públicas

Os modelos de dados se baseiam em padrões abertos: ISO 20022 e a documentação pública do Pix e do Banco Central.

## Licença

MIT
