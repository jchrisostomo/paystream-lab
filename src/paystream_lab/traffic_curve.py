"""Movimento de Pix ao longo do dia (simulação).

Ideia: o movimento sobe devagar do vale (5h) até o pico (20h30) e cai mais
rápido até o vale do dia seguinte. Cada trecho é uma meia-onda de cosseno,
então a curva não tem "quinas" nas junções.
"""

import math
import random
from datetime import datetime, timedelta

SECONDS_PER_DAY = 24 * 60 * 60
MINUTES_PER_DAY = 24 * 60


# --------------------------------------------------------------------------
# 1) A curva do dia
# --------------------------------------------------------------------------

def smooth_rise(progress):
    """Sobe de 0 até 1, suavemente.

    `progress` vai de 0 (começo do trecho) até 1 (fim do trecho).
    Nas pontas a curva é plana, por isso a junção não forma quina.
    """
    return (1 - math.cos(math.pi * progress)) / 2


def smooth_fall(progress):
    """Desce de 1 até 0, suavemente (o espelho de `smooth_rise`)."""
    return (1 + math.cos(math.pi * progress)) / 2


def activity_level(hour, valley_hour=5.0, peak_hour=20.5, peak_to_valley_ratio=5.0):
    """Nível de movimento numa hora do dia (0 <= hour < 24).

    Devolve 1.0 no pico e 1 / peak_to_valley_ratio no vale.
    Exemplo com os padrões: pico = 1.0 e vale = 0.2.
    """
    peak_level = 1.0
    valley_level = 1.0 / peak_to_valley_ratio

    if valley_hour <= hour < peak_hour:
        # Subida: do vale (5h) até o pico (20h30).
        rise_duration = peak_hour - valley_hour
        progress = (hour - valley_hour) / rise_duration
        blend = smooth_rise(progress)
    else:
        # Queda: do pico (20h30) até o vale do dia seguinte (5h).
        if hour < valley_hour:
            hour += 24  # madrugada: 2h vira 26h, para a conta continuar
        fall_duration = (valley_hour + 24) - peak_hour
        progress = (hour - peak_hour) / fall_duration
        blend = smooth_fall(progress)

    # blend = 0 -> vale; blend = 1 -> pico
    return valley_level + (peak_level - valley_level) * blend


def average_activity(**curve):
    """Média do nível de movimento ao longo do dia (olhando minuto a minuto)."""
    levels = [activity_level(minute / 60, **curve) for minute in range(MINUTES_PER_DAY)]
    return sum(levels) / len(levels)


# --------------------------------------------------------------------------
# 2) Sorteando os horários dos eventos
# --------------------------------------------------------------------------

def events_in_day(day, events_per_day, **curve):
    """Sorteia os horários dos eventos de um dia, seguindo a curva.

    day              -> a data (datetime)
    events_per_day   -> média de eventos no dia
    **curve          -> valley_hour, peak_hour, peak_to_valley_ratio (opcionais)
    """
    # Taxa (eventos por segundo) no horário de pico. Como a curva quase
    # sempre fica abaixo de 1.0, o pico precisa ser mais alto que a média.
    average_rate = events_per_day / SECONDS_PER_DAY
    peak_rate = average_rate / average_activity(**curve)

    event_times = []
    seconds = 0.0  # segundos desde 00:00

    while True:
        # Sorteia o próximo "candidato", sempre na taxa de pico (rápida).
        seconds += random.expovariate(peak_rate)
        if seconds >= SECONDS_PER_DAY:
            break  # passou do fim do dia

        # Mantém o candidato com chance igual ao nível de movimento da hora:
        # à noite (nível ~1.0) quase todos ficam; de madrugada (~0.2) só 1 em 5.
        hour = seconds / 3600
        chance_to_keep = activity_level(hour, **curve)
        if random.random() < chance_to_keep:
            event_times.append(day + timedelta(seconds=seconds))

    return event_times


# --------------------------------------------------------------------------
# 3) Teste rápido (roda só com: python arquivo.py)
# --------------------------------------------------------------------------

if __name__ == "__main__":
    random.seed(42)  # mesma semente = mesmo resultado em toda execução

    events = events_in_day(datetime(2026, 12, 6), events_per_day=10000)

    count_by_hour = [0] * 24
    for event in events:
        count_by_hour[event.hour] += 1

    print(f"Total de eventos: {len(events)}")
    for hour, count in enumerate(count_by_hour):
        bar = "#" * (count // 20)
        print(f"{hour:02d}h {count:4d} {bar}")
