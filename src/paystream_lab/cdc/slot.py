SLOT = "paystream_slot"


def ler_mudancas(conn, limite):
    consulta = (
        "SELECT lsn::text, xid, data "
        "FROM pg_logical_slot_peek_changes(%s, NULL, %s)"
    )
    with conn.cursor() as cur:
        cur.execute(consulta, (SLOT, limite))
        return cur.fetchall()


def descartar_mudancas(conn, limite):
    consulta = "SELECT count(*) FROM pg_logical_slot_get_changes(%s, NULL, %s)"
    with conn.cursor() as cur:
        cur.execute(consulta, (SLOT, limite))
        quantidade = cur.fetchone()[0]
    conn.commit()
    return quantidade
