"""Stream: gera vendas continuamente, com um relógio simulado e ciclo de vida.

Uso (a partir da raiz do projeto):
    python src/paystream_lab/generator/stream.py --rate 2 --clock-speed 60

--rate         média de vendas por segundo REAL (ao longo do dia simulado)
--clock-speed  segundos simulados que passam a cada segundo real.
               Com 60, um dia simulado dura 24 minutos reais, e o stream
               mostra tardes movimentadas e madrugadas calmas rapidamente.

Cada venda segue um ciclo de vida, em transações separadas (como num sistema
real). Os horários gravados são os do relógio simulado:

    criação        INSERT em cob (ATIVA, revisão 0)
    +10 s a 1 h    paga (90%): INSERT em pix + UPDATE em cob (CONCLUIDA, revisão 1)
                   removida (3%): UPDATE em cob (REMOVIDA_PELO_USUARIO_RECEBEDOR
                   ou REMOVIDA_PELO_PSP). Os outros 7% ficam ATIVA.
    +1 h a 48 h    devolução do pix (5%): INSERT em devolucao (EM_PROCESSAMENTO)
    +5 s a 60 s    UPDATE em devolucao (DEVOLVIDO ou NAO_REALIZADO)

O relógio simulado continua de onde os dados pararam: começa no maior horário
já gravado no banco (se o banco estiver vazio, hoje às 00h, horário da loja).
Ao reiniciar, o stream também retoma o que ficou pendente no banco: as
cobranças ATIVA criadas na última hora simulada e as devoluções
EM_PROCESSAMENTO. (Com --start, o relógio é forçado e nada é retomado.)

Com --max-sales, ao atingir o limite o stream fecha o que dá para fechar na
próxima hora simulada antes de sair. Com Ctrl+C ele para na hora.
"""

import argparse
import heapq
import itertools
import random
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from database import (
    apply_payment,
    connect,
    insert_cob,
    insert_devolucao,
    latest_timestamp,
    pending_cobs,
    pending_devolucoes,
    update_cob,
    update_devolucao,
)
from sale import (
    MAX_REACTION_SECONDS,
    PROBABILITY_REFUND,
    draw_outcome,
    make_cob,
    open_devolucao,
    pay_cob,
    refund_delay_seconds,
    remove_cob,
    seconds_to_react,
    settle_delay_seconds,
    settle_devolucao,
)
from traffic_curve import activity_level, average_activity

STORE_TIMEZONE = ZoneInfo("America/Sao_Paulo")


def hour_of_day(moment):
    """Hora do dia como número decimal (20h30 -> 20.5), para a curva."""
    return moment.hour + moment.minute / 60 + moment.second / 3600


def start_of_today():
    return datetime.now(STORE_TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)


# --------------------------------------------------------------------------
# Agenda de eventos futuros (ordenada pelo relógio simulado)
# --------------------------------------------------------------------------

class Agenda:
    """Fila de eventos que acontecem quando o relógio simulado os alcança."""

    def __init__(self):
        self._heap = []
        self._order = itertools.count()  # desempata eventos no mesmo instante

    def add(self, due, kind, payload):
        heapq.heappush(self._heap, (due, next(self._order), kind, payload))

    def pop_until(self, limit):
        """Retira, em ordem, os eventos com horário até `limit`.

        É um gerador preguiçoso: um evento tratado pode agendar outro, e o novo
        também sai nesta mesma passada se o horário dele couber no limite.
        """
        while self._heap and self._heap[0][0] <= limit:
            due, _, kind, payload = heapq.heappop(self._heap)
            yield due, kind, payload


def schedule_outcome(agenda, cob, due):
    """Sorteia o destino de uma cobrança ATIVA e agenda o evento (se houver)."""
    outcome = draw_outcome()
    if outcome == "paid":
        agenda.add(due, "pay", cob)
    elif outcome == "removed":
        agenda.add(due, "remove", cob)
    # "active": a cobrança segue ATIVA e nada acontece com ela


def run_event(conn, agenda, due, kind, payload):
    """Executa um evento: uma transação no banco, com o horário `due`."""
    # o banco devolve horários em UTC; mostramos no fuso da loja
    stamp = f"{due.astimezone(STORE_TIMEZONE):%Y-%m-%d %H:%M:%S}"

    if kind == "pay":
        cob, pix = pay_cob(payload, due)
        apply_payment(conn, cob, pix)
        print(f"{stamp}  pagamento  R$ {pix['valor']}")
        if random.random() < PROBABILITY_REFUND:
            agenda.add(due + timedelta(seconds=refund_delay_seconds()), "refund_open", pix)

    elif kind == "remove":
        cob = remove_cob(payload, due)
        update_cob(conn, cob)
        print(f"{stamp}  cobrança {cob['status']}")

    elif kind == "refund_open":
        devolucao = open_devolucao(payload, due)
        insert_devolucao(conn, devolucao)
        agenda.add(due + timedelta(seconds=settle_delay_seconds()), "refund_settle", devolucao)
        print(f"{stamp}  devolução pedida  R$ {devolucao['valor']}")

    elif kind == "refund_settle":
        devolucao = settle_devolucao(payload, due)
        update_devolucao(conn, devolucao)
        print(f"{stamp}  devolução {devolucao['status']}")


def resume_pending(conn, agenda, now):
    """Reagenda o que ficou pendente no banco quando o stream foi parado.

    Só as cobranças ATIVA da última hora simulada (o prazo máximo de reação):
    as mais antigas, como as ATIVA do backfill, já tiveram o destino delas.
    O destino é sorteado de novo, com o mesmo prazo de antes.
    """
    since = now - timedelta(seconds=MAX_REACTION_SECONDS)
    cobs = pending_cobs(conn, since)
    devolucoes = pending_devolucoes(conn)

    for cob in cobs:
        due = max(now, cob["criado_em"] + timedelta(seconds=seconds_to_react()))
        schedule_outcome(agenda, cob, due)
    for devolucao in devolucoes:
        due = max(now, devolucao["horario_solicitacao"] + timedelta(seconds=settle_delay_seconds()))
        agenda.add(due, "refund_settle", devolucao)

    if cobs or devolucoes:
        print(f"Retomado do banco: {len(cobs)} cobranças ATIVA e "
              f"{len(devolucoes)} devoluções EM_PROCESSAMENTO.")


def flush(conn, agenda, now):
    """Fecha o que cabe na próxima hora simulada, sem abrir devoluções novas."""
    limit = now + timedelta(seconds=MAX_REACTION_SECONDS + 60)
    for due, kind, payload in agenda.pop_until(limit):
        if kind != "refund_open":
            run_event(conn, agenda, due, kind, payload)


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

    agenda = Agenda()
    if not args.start:
        resume_pending(conn, agenda, simulated_now)

    sales_count = 0
    print(f"Stream iniciado em {simulated_now:%Y-%m-%d %H:%M} (simulado). Ctrl+C para parar.")

    try:
        while args.max_sales is None or sales_count < args.max_sales:
            # Espera até o próximo "candidato" e avança o relógio simulado.
            wait_seconds = random.expovariate(peak_rate)
            time.sleep(wait_seconds)
            simulated_now += timedelta(seconds=wait_seconds * args.clock_speed)

            # Primeiro, o que estava agendado e o relógio já alcançou.
            for due, kind, payload in agenda.pop_until(simulated_now):
                run_event(conn, agenda, due, kind, payload)

            # Mantém o candidato com chance igual ao nível de movimento da hora.
            if random.random() < activity_level(hour_of_day(simulated_now)):
                sales_count += 1
                cob = make_cob(simulated_now, sales_count)
                insert_cob(conn, cob)
                print(f"{simulated_now:%Y-%m-%d %H:%M:%S}  venda {sales_count}  cobrança criada")
                schedule_outcome(agenda, cob,
                                 simulated_now + timedelta(seconds=seconds_to_react()))

        # Chegou ao --max-sales: fecha o que dá para fechar e sai.
        flush(conn, agenda, simulated_now)
    except KeyboardInterrupt:
        print("\nStream parado.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
