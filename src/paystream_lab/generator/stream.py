"""Stream: gera vendas continuamente, com um relógio simulado.

Uso (a partir da raiz do projeto):
    python src/paystream_lab/generator/stream.py --rate 2 --clock-speed 60

--rate         média de vendas por segundo REAL (ao longo do dia simulado)
--clock-speed  segundos simulados que passam a cada segundo real.
               Com 60, um dia simulado dura 24 minutos reais, e o stream
               mostra tardes movimentadas e madrugadas calmas rapidamente.

O relógio simulado continua de onde os dados pararam: começa no maior horário
já gravado no banco (se o banco estiver vazio, hoje às 00h, horário da loja).
Assim, parar e rodar de novo não sobrepõe horários. Pare com Ctrl+C.
"""

import argparse
import random
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from database import connect, latest_timestamp, write_sales
from sale import make_sale
from traffic_curve import activity_level, average_activity

STORE_TIMEZONE = ZoneInfo("America/Sao_Paulo")


def hour_of_day(moment):
    """Hora do dia como número decimal (20h30 -> 20.5), para a curva."""
    return moment.hour + moment.minute / 60 + moment.second / 3600


def start_of_today():
    return datetime.now(STORE_TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)


def main():
    parser = argparse.ArgumentParser(description="Gera vendas continuamente (stream).")
    parser.add_argument("--rate", type=float, default=2.0,
                        help="vendas por segundo real, em média (padrão: 2)")
    parser.add_argument("--clock-speed", type=float, default=60.0,
                        help="segundos simulados por segundo real (padrão: 60)")
    parser.add_argument("--start", default=None,
                        help="força o dia inicial, AAAA-MM-DD, à meia-noite "
                             "(padrão: continua do último horário no banco)")
    parser.add_argument("--max-sales", type=int, default=None,
                        help="para depois de N vendas (padrão: roda até Ctrl+C)")
    parser.add_argument("--seed", type=int, default=None,
                        help="semente do sorteio (mesmo valor = mesmos dados)")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    # Taxa (vendas por segundo real) no pico da curva. A curva fica quase
    # sempre abaixo de 1.0, então o pico precisa ser mais alto que a média.
    peak_rate = args.rate / average_activity()

    conn = connect()

    # De onde o relógio simulado começa:
    # 1) --start, se você pediu um dia; 2) senão, o último horário no banco;
    # 3) senão (banco vazio), hoje às 00h.
    if args.start:
        simulated_now = datetime.strptime(args.start, "%Y-%m-%d").replace(tzinfo=STORE_TIMEZONE)
    else:
        last_saved = latest_timestamp(conn)
        if last_saved is not None:
            simulated_now = last_saved.astimezone(STORE_TIMEZONE)
        else:
            simulated_now = start_of_today()

    sales_count = 0
    print(f"Stream iniciado em {simulated_now:%Y-%m-%d %H:%M} (simulado). Ctrl+C para parar.")

    try:
        while args.max_sales is None or sales_count < args.max_sales:
            # Espera até o próximo "candidato" e avança o relógio simulado.
            wait_seconds = random.expovariate(peak_rate)
            time.sleep(wait_seconds)
            simulated_now += timedelta(seconds=wait_seconds * args.clock_speed)

            # Mantém o candidato com chance igual ao nível de movimento da hora.
            if random.random() < activity_level(hour_of_day(simulated_now)):
                sales_count += 1
                # Cada venda é uma transação. A venda chega pronta, e nenhum
                # horário passa do relógio simulado.
                sale = make_sale(simulated_now, sales_count, latest_allowed=simulated_now)
                write_sales(conn, [sale])
                print(f"{simulated_now:%Y-%m-%d %H:%M:%S}  venda {sales_count}")
    except KeyboardInterrupt:
        print("\nStream parado.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
