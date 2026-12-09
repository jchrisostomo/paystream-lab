"""Backfill: gera o histórico de vendas e grava no Postgres, em lotes.

Uso (a partir da raiz do projeto):
    python src/paystream_lab/generator/backfill.py --n-cob 10000 --months 18

Antes de rodar, confira se NÃO existe slot de replicação (CDC) no banco:
    SELECT slot_name FROM pg_replication_slots;
Com um slot ativo, o Postgres guarda o WAL de todas as linhas e o disco enche.
"""

import argparse
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from database import connect, write_sales
from sale import make_sale
from traffic_curve import events_in_day

# A curva do dia (pico às 20h30) vale no horário da loja, não em UTC.
STORE_TIMEZONE = ZoneInfo("America/Sao_Paulo")

BATCH_SIZE = 20_000  # vendas gravadas por vez


def history_days(months):
    """Os dias do histórico (meia-noite, horário da loja), do mais antigo
    ao mais novo. O histórico termina ontem, e o stream continua de hoje."""
    today = datetime.now(STORE_TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)
    last_day = today - timedelta(days=1)
    total_days = months * 30
    return [last_day - timedelta(days=back) for back in range(total_days - 1, -1, -1)]


def generate_sales(n_cob, months):
    """Gera as vendas do histórico, uma a uma, dia a dia.

    n_cob é a média total de cobranças: o número exato varia um pouco,
    porque os horários são sorteados.
    """
    days = history_days(months)
    events_per_day = n_cob / len(days)
    latest_allowed = datetime.now(STORE_TIMEZONE) - timedelta(minutes=1)

    sale_number = 0
    for day in days:
        for created_at in events_in_day(day, events_per_day):
            sale_number += 1
            yield make_sale(created_at, sale_number, latest_allowed)


def main():
    parser = argparse.ArgumentParser(description="Gera o histórico (backfill).")
    parser.add_argument("--n-cob", type=int, default=1_000_000,
                        help="quantidade média de cobranças (padrão: 1000000)")
    parser.add_argument("--months", type=int, default=18,
                        help="meses de histórico, de 30 dias (padrão: 18)")
    parser.add_argument("--seed", type=int, default=None,
                        help="semente do sorteio (mesmo valor = mesmos dados)")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    conn = connect()
    batch = []
    total = 0

    for sale in generate_sales(args.n_cob, args.months):
        batch.append(sale)
        if len(batch) >= BATCH_SIZE:
            write_sales(conn, batch)
            total += len(batch)
            print(f"{total} vendas gravadas...")
            batch = []

    if batch:  # o último lote, mais curto
        write_sales(conn, batch)
        total += len(batch)

    conn.close()
    print(f"Pronto: {total} vendas (cobranças) gravadas.")


if __name__ == "__main__":
    main()
