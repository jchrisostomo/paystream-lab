"""Conexão com o Postgres e gravação das vendas (cob, pix e devolucao)."""

import os

import psycopg

# Ordem das colunas em cada tabela (as chaves dos dicionários de sale.py).
COB_COLUMNS = [
    "txid", "revisao", "status", "chave", "calendario_criacao",
    "calendario_expiracao", "valor_original", "solicitacao_pagador",
    "criado_em", "atualizado_em",
]
PIX_COLUMNS = [
    "end_to_end_id", "txid", "valor", "horario", "chave", "info_pagador",
    "criado_em", "atualizado_em",
]
DEVOLUCAO_COLUMNS = [
    "end_to_end_id", "id", "rtr_id", "valor", "natureza", "descricao",
    "horario_solicitacao", "horario_liquidacao", "status", "motivo",
    "criado_em", "atualizado_em",
]


def connect():
    """Abre a conexão. Os padrões servem para o Floci; as variáveis de
    ambiente PGHOST, PGPORT, PGDATABASE, PGUSER e PGPASSWORD mudam cada um."""
    return psycopg.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "7001"),
        dbname=os.getenv("PGDATABASE", "paystream"),
        user=os.getenv("PGUSER", "paystream"),
        password=os.getenv("PGPASSWORD", "postgres"),
    )


def latest_timestamp(conn):
    """Maior horário já gravado nas três tabelas (ou None se estiverem vazias).

    O stream usa isso para continuar de onde parou. GREATEST ignora os
    valores nulos; só devolve None se as três tabelas estiverem vazias.
    """
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT GREATEST(
                (SELECT max(atualizado_em) FROM cob),
                (SELECT max(atualizado_em) FROM pix),
                (SELECT max(atualizado_em) FROM devolucao)
            )
            """
        )
        return cursor.fetchone()[0]


def write_sales(conn, sales):
    """Grava uma lista de vendas, cada uma uma tupla (cob, pix, devolucao).

    `pix` e `devolucao` podem ser None. A ordem importa por causa das chaves
    estrangeiras: cob primeiro, depois pix, depois devolucao.
    Tudo vai numa única transação: ou grava o lote inteiro, ou nada.
    """
    cobs = [cob for cob, _, _ in sales]
    pixes = [pix for _, pix, _ in sales if pix is not None]
    devolucoes = [dev for _, _, dev in sales if dev is not None]

    with conn.cursor() as cursor:
        _copy_rows(cursor, "cob", COB_COLUMNS, cobs)
        _copy_rows(cursor, "pix", PIX_COLUMNS, pixes)
        _copy_rows(cursor, "devolucao", DEVOLUCAO_COLUMNS, devolucoes)
    conn.commit()


def _copy_rows(cursor, table, columns, rows):
    """Envia as linhas de uma tabela com COPY (a forma mais rápida)."""
    if not rows:
        return
    with cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row([row[column] for column in columns])
