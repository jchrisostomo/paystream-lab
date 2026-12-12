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


# --------------------------------------------------------------------------
# Escrita linha a linha (stream): cada função é uma transação
# --------------------------------------------------------------------------

def _insert_row(cursor, table, columns, row):
    """INSERT de uma linha. Nomes de tabela e colunas vêm das constantes acima."""
    marks = ", ".join(["%s"] * len(columns))
    cursor.execute(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
        [row[column] for column in columns],
    )


def _update_cob(cursor, cob):
    cursor.execute(
        "UPDATE cob SET status = %s, revisao = %s, atualizado_em = %s WHERE txid = %s",
        (cob["status"], cob["revisao"], cob["atualizado_em"], cob["txid"]),
    )


def insert_cob(conn, cob):
    """Cobrança recém-criada (ATIVA, revisão 0)."""
    with conn.cursor() as cursor:
        _insert_row(cursor, "cob", COB_COLUMNS, cob)
    conn.commit()


def apply_payment(conn, cob, pix):
    """Pagamento: INSERT do pix e UPDATE da cobrança, na mesma transação."""
    with conn.cursor() as cursor:
        _insert_row(cursor, "pix", PIX_COLUMNS, pix)
        _update_cob(cursor, cob)
    conn.commit()


def update_cob(conn, cob):
    """Atualiza status, revisão e horário de uma cobrança (por exemplo, removida)."""
    with conn.cursor() as cursor:
        _update_cob(cursor, cob)
    conn.commit()


def insert_devolucao(conn, devolucao):
    with conn.cursor() as cursor:
        _insert_row(cursor, "devolucao", DEVOLUCAO_COLUMNS, devolucao)
    conn.commit()


def update_devolucao(conn, devolucao):
    """Fecha a devolução: status, liquidação, motivo e horário de atualização."""
    with conn.cursor() as cursor:
        cursor.execute(
            """
            UPDATE devolucao
            SET status = %s, horario_liquidacao = %s, motivo = %s, atualizado_em = %s
            WHERE end_to_end_id = %s AND id = %s
            """,
            (
                devolucao["status"], devolucao["horario_liquidacao"],
                devolucao["motivo"], devolucao["atualizado_em"],
                devolucao["end_to_end_id"], devolucao["id"],
            ),
        )
    conn.commit()


def pending_cobs(conn, since):
    """Cobranças ATIVA criadas a partir de `since` (o stream as retoma ao reiniciar)."""
    with conn.cursor() as cursor:
        cursor.execute(
            f"SELECT {', '.join(COB_COLUMNS)} FROM cob "
            "WHERE status = 'ATIVA' AND criado_em >= %s ORDER BY criado_em",
            (since,),
        )
        return [dict(zip(COB_COLUMNS, row)) for row in cursor.fetchall()]


def pending_devolucoes(conn):
    """Devoluções ainda EM_PROCESSAMENTO (o backfill não deixa nenhuma)."""
    with conn.cursor() as cursor:
        cursor.execute(
            f"SELECT {', '.join(DEVOLUCAO_COLUMNS)} FROM devolucao "
            "WHERE status = 'EM_PROCESSAMENTO' ORDER BY horario_solicitacao"
        )
        return [dict(zip(DEVOLUCAO_COLUMNS, row)) for row in cursor.fetchall()]
