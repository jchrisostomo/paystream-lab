# paystream-lab

Pipeline de dados orientado a eventos, de ponta a ponta, sobre pagamentos instantâneos sintéticos. Projeto de portfólio de engenharia de dados que roda 100% local, sobre uma AWS emulada.

## Como funciona

```
Simulador -> Postgres -> cdc-replicator -> Kinesis -> Firehose -> S3 (bronze) -> dbt (silver e gold) -> Metabase
```

- **Origem:** um simulador grava pagamentos e seus eventos no Postgres.
- **Streaming:** o `cdc-replicator` publica no Kinesis as mudanças capturadas do Postgres, e o Firehose as grava cruas no S3, particionadas por data e hora.
- **Transformação:** o dbt organiza em silver (eventos deduplicados e ordenados) e gold (métricas).
- **Consumo:** dashboards no Metabase.
- **Infraestrutura:** toda a AWS é criada com Terraform.

## Pré-requisito

Este projeto usa a AWS local do [data-lab](https://github.com/jchrisostomo/data-lab), que precisa estar rodando em `http://localhost:4566`.

## Stack

| Camada | Tecnologia |
|---|---|
| Infraestrutura como código | Terraform |
| Nuvem local | [Floci](https://github.com/jchrisostomo/data-lab) (AWS emulada) |
| Origem | PostgreSQL 16 (RDS) com replicação lógica |
| Streaming | Kinesis e Firehose |
| Data lake | S3 (bronze, silver e gold) |
| Transformação | dbt |
| Visualização | Metabase |
| Gerador de dados | Python 3.12, [uv](https://docs.astral.sh/uv/) e `psycopg` |

## Status

| Etapa | Situação |
|---|---|
| Buckets S3 (bronze, silver e gold) com Terraform | Pronto |
| Banco RDS PostgreSQL com replicação lógica | Pronto |
| Tabelas `cob`, `pix` e `devolucao` (migração V1) | Pronto |
| Gerador de dados sintéticos (`backfill` e `stream`) | Pronto |
| Transporte testado à mão: Kinesis e Firehose até o S3 | Pronto |
| Kinesis e Firehose com Terraform | A fazer |
| `cdc-replicator` (slot de replicação até o Kinesis) | A fazer |
| dbt (silver e gold) | A fazer |
| Dashboards no Metabase | A fazer |

## Como rodar

O roteiro completo, com todos os comandos e as conferências, está em [docs/ambiente-do-zero.md](docs/ambiente-do-zero.md). Em resumo:

```bash
# 1. Subir a AWS local (na pasta do data-lab)
make up

# 2. Criar o banco (na pasta terraform/)
cp local.auto.tfvars.example local.auto.tfvars   # e preencha a senha
terraform init && terraform apply

# 3. Conceder a permissão de replicação e criar as tabelas (veja o roteiro)
psql -h localhost -p 7001 -U paystream -d paystream -v ON_ERROR_STOP=1 -f db/migrations/V1__create_tables.sql

# 4. Gerar o histórico e depois os eventos novos (na raiz do projeto)
uv sync
uv run python src/paystream_lab/generator/backfill.py --n-cob 1000000 --months 18
uv run python src/paystream_lab/generator/stream.py --rate 2 --clock-speed 60
```

Rode o `backfill` **antes** de criar o slot de replicação do CDC. Os dados são todos sintéticos.

## Estrutura do projeto

```text
paystream-lab/
├── db/migrations/       # migrações SQL (V1__create_tables.sql)
├── docs/                # documentação do projeto
├── src/paystream_lab/
│   └── generator/       # gerador de dados (backfill e stream)
├── terraform/           # infraestrutura (S3 e RDS)
├── pyproject.toml
└── uv.lock
```

## Documentação

| Documento | Assunto |
|---|---|
| [ambiente-do-zero.md](docs/ambiente-do-zero.md) | Montar o ambiente do zero, na ordem |
| [modelo-de-dados.md](docs/modelo-de-dados.md) | Desenho das tabelas e regras de negócio |
| [migracao-v1.md](docs/migracao-v1.md) | A migração V1 e seus testes |
| [postgres-cdc.md](docs/postgres-cdc.md) | Postgres com Terraform e replicação lógica (CDC) |
| [planejamento-gerador.md](docs/planejamento-gerador.md) | Gerador de dados: decisões, parâmetros e como rodar |
| [transporte-kinesis-firehose.md](docs/transporte-kinesis-firehose.md) | Teste do Kinesis e do Firehose e a decisão de usar o Firehose |
| [referencia-pix-api.md](docs/referencia-pix-api.md) | Resumo da API Pix usada como referência |

## Convenção de commits

Mensagens em inglês, no formato `tipo(escopo): descrição`, como `feat(infra): add RDS PostgreSQL module`. Tipos usados: `feat`, `fix`, `chore` e `docs`.

## Referências públicas

Os modelos de dados se baseiam em padrões abertos: ISO 20022 e a documentação pública do Pix e do Banco Central.

## Licença

MIT
