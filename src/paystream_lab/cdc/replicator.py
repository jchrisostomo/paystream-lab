import time

from paystream_lab.cdc.kinesis import criar_cliente, enviar
from paystream_lab.cdc.parser import parse_change
from paystream_lab.cdc.slot import descartar_mudancas, ler_mudancas
from paystream_lab.generator.database import connect

LIMITE = 500
PAUSA = 2


def processar_lote(conn, cliente):
    linhas = ler_mudancas(conn, LIMITE)
    if not linhas:
        return 0

    eventos = []
    for lsn, xid, data in linhas:
        evento = parse_change(data)
        if evento is None:
            continue
        evento["lsn"] = lsn
        evento["xid"] = xid
        eventos.append(evento)

    enviar(cliente, eventos)
    descartar_mudancas(conn, linhas[-1][0], len(linhas))
    print(f"{len(eventos)} eventos enviados", flush=True)
    return len(linhas)


def main():
    conn = connect()
    cliente = criar_cliente()
    print("replicator iniciado (Ctrl+C para parar)", flush=True)
    try:
        while True:
            if processar_lote(conn, cliente) == 0:
                time.sleep(PAUSA)
    except KeyboardInterrupt:
        print("encerrando")


if __name__ == "__main__":
    main()
