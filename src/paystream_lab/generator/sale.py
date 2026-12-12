"""Montagem de uma venda: uma cob e, conforme os sorteios, um pix e uma devolucao.

Os dados são SINTÉTICOS. O desenho das tabelas está em docs/modelo-de-dados.md.
"""

import random
import uuid
from datetime import timedelta, timezone
from decimal import Decimal

# --------------------------------------------------------------------------
# Regras dos sorteios (mude aqui para testar outros cenários)
# --------------------------------------------------------------------------

PROBABILITY_PAID = 0.90           # a cobrança foi paga (vira um pix)
PROBABILITY_STILL_ACTIVE = 0.07   # segue ativa; o que sobra é removida
PROBABILITY_REFUND = 0.05         # o pix teve devolução
PROBABILITY_FULL_REFUND = 0.60    # devolução do valor todo (senão, parcial)
PROBABILITY_REFUND_FAILED = 0.05  # a devolução não foi realizada

# 3 chaves Pix fictícias da loja e 5 bancos (ISPB de 8 dígitos) fictícios.
STORE_KEYS = [
    "3f2b8a10-5c4d-4e7a-9b1f-000000000001",
    "3f2b8a10-5c4d-4e7a-9b1f-000000000002",
    "3f2b8a10-5c4d-4e7a-9b1f-000000000003",
]
BANK_CODES = ["10000001", "10000002", "10000003", "10000004", "10000005"]


# --------------------------------------------------------------------------
# Ajudantes
# --------------------------------------------------------------------------

def money(value):
    """Valor em reais com 2 casas, como Decimal (sem erro de arredondamento)."""
    return Decimal(f"{value:.2f}")


def not_after(moment, latest_allowed):
    """Impede que um horário passe do limite (para não gerar horário no futuro)."""
    if latest_allowed is not None and moment > latest_allowed:
        return latest_allowed
    return moment


def compact_time(moment):
    """Horário em UTC no formato aaaammddhhmm (12 caracteres), usado nos IDs."""
    return moment.astimezone(timezone.utc).strftime("%Y%m%d%H%M")


# --------------------------------------------------------------------------
# 1) cob
# --------------------------------------------------------------------------

def make_cob(created_at, sale_number):
    """Cria uma cobrança recém-nascida: ATIVA, revisão 0."""
    return {
        "txid": uuid.uuid4().hex,  # 32 caracteres hexadecimais
        "revisao": 0,
        "status": "ATIVA",
        "chave": random.choice(STORE_KEYS),
        "calendario_criacao": created_at,
        "calendario_expiracao": 86400,  # 24 horas, em segundos
        # de 5 a 500 reais, com mais valores pequenos que grandes
        "valor_original": money(5 + 495 * random.random() ** 3),
        # 1 em cada 3 cobranças tem texto
        "solicitacao_pagador": f"Pedido {sale_number}" if sale_number % 3 == 0 else None,
        "criado_em": created_at,
        "atualizado_em": created_at,
    }


# --------------------------------------------------------------------------
# 2) pix
# --------------------------------------------------------------------------

def make_pix(cob, paid_at):
    """Cria o pix que pagou a cobrança.

    end_to_end_id = E + ISPB (8) + aaaammddhhmm (12) + 11 caracteres = 32.
    """
    end_to_end_id = (
        "E"
        + random.choice(BANK_CODES)
        + compact_time(paid_at)
        + uuid.uuid4().hex[:11]
    )
    return {
        "end_to_end_id": end_to_end_id,
        "txid": cob["txid"],
        "valor": cob["valor_original"],  # o pix paga o valor da cobrança
        "horario": paid_at,
        "chave": cob["chave"],
        # 1 em cada 10 pix tem texto do pagador
        "info_pagador": "Obrigado!" if random.random() < 0.10 else None,
        "criado_em": paid_at,
        "atualizado_em": paid_at,
    }


# --------------------------------------------------------------------------
# 3) devolucao
# --------------------------------------------------------------------------

def refund_amount(pix):
    """Valor de uma devolução: o total (60%) ou uma parte de 10% a 90% do pix."""
    if random.random() < PROBABILITY_FULL_REFUND:
        return pix["valor"]
    # parcial: de 10% a 90% do valor, no mínimo 1 centavo
    partial = float(pix["valor"]) * (0.10 + 0.80 * random.random())
    return max(Decimal("0.01"), money(partial))


def make_devolucao(pix, requested_at, latest_allowed=None):
    """Cria uma devolução (total ou parcial) do pix.

    Com uma devolução por pix, a soma nunca passa do valor do pix.
    """
    failed = random.random() < PROBABILITY_REFUND_FAILED

    amount = refund_amount(pix)

    if failed:
        settled_at = None  # não realizada: nunca liquidou
    else:
        settled_at = not_after(
            requested_at + timedelta(seconds=5 + random.random() * 55),
            latest_allowed,
        )

    return {
        "end_to_end_id": pix["end_to_end_id"],
        "id": "dev" + uuid.uuid4().hex[:10],
        # rtr_id = D + ISPB do pix (8) + aaaammddhhmm (12) + 11 caracteres = 32
        "rtr_id": (
            "D" + pix["end_to_end_id"][1:9]
            + compact_time(requested_at)
            + uuid.uuid4().hex[:11]
        ),
        "valor": amount,
        "natureza": "ORIGINAL",
        "descricao": None,
        "horario_solicitacao": requested_at,
        "horario_liquidacao": settled_at,
        "status": "NAO_REALIZADO" if failed else "DEVOLVIDO",
        "motivo": "Saldo insuficiente" if failed else None,
        "criado_em": requested_at,
        "atualizado_em": settled_at or requested_at,
    }


# --------------------------------------------------------------------------
# 4) A venda inteira
# --------------------------------------------------------------------------

def make_sale(created_at, sale_number, latest_allowed=None):
    """Monta uma venda e devolve a tupla (cob, pix, devolucao).

    created_at      -> quando a cobrança nasce
    sale_number     -> número da venda (só enfeita o texto "Pedido N")
    latest_allowed  -> último horário permitido; nenhum horário passa dele.
                       No backfill é "agora"; no stream é o relógio simulado.
    `pix` e `devolucao` são None quando o sorteio não os cria.
    """
    cob = make_cob(created_at, sale_number)
    pix = None
    devolucao = None

    roll = random.random()
    seconds_to_react = 10 + random.random() * 3590  # de 10 s a 1 h

    if roll < PROBABILITY_PAID:
        # Paga: nasce o pix e a cobrança vira CONCLUIDA (revisão 1).
        paid_at = not_after(created_at + timedelta(seconds=seconds_to_react), latest_allowed)
        pix = make_pix(cob, paid_at)
        cob["status"] = "CONCLUIDA"
        cob["revisao"] = 1
        cob["atualizado_em"] = paid_at

        if random.random() < PROBABILITY_REFUND:
            # a devolução é pedida de 1 hora a 15 dias depois do pix
            requested_at = not_after(
                paid_at + timedelta(seconds=3600 + random.random() * 15 * 86400),
                latest_allowed,
            )
            devolucao = make_devolucao(pix, requested_at, latest_allowed)

    elif roll >= PROBABILITY_PAID + PROBABILITY_STILL_ACTIVE:
        # Removida pela loja (revisão 1). O que sobra do sorteio fica ATIVA.
        removed_at = not_after(created_at + timedelta(seconds=seconds_to_react), latest_allowed)
        cob["status"] = "REMOVIDA_PELO_USUARIO_RECEBEDOR"
        cob["revisao"] = 1
        cob["atualizado_em"] = removed_at

    return cob, pix, devolucao


# --------------------------------------------------------------------------
# 5) Ciclo de vida no stream
# --------------------------------------------------------------------------
# No stream, a venda não nasce pronta: cada etapa é uma transação separada
# (INSERT na criação e UPDATE quando o estado muda), como num sistema real.
# O backfill continua usando make_sale, que monta o estado final de uma vez.

SHARE_REMOVED_BY_PSP = 1 / 3   # das cobranças removidas, a fração removida pelo PSP
MAX_REACTION_SECONDS = 3600    # prazo máximo para uma cobrança ser paga ou removida


def draw_outcome():
    """Sorteia o destino de uma cobrança ATIVA: "paid", "removed" ou "active"."""
    roll = random.random()
    if roll < PROBABILITY_PAID:
        return "paid"
    if roll < PROBABILITY_PAID + PROBABILITY_STILL_ACTIVE:
        return "active"
    return "removed"


def seconds_to_react():
    """Tempo até a cobrança ser paga ou removida: de 10 s a 1 h."""
    return 10 + random.random() * (MAX_REACTION_SECONDS - 10)


def pay_cob(cob, paid_at):
    """Devolve (cob atualizada, pix): a cobrança vira CONCLUIDA (revisão 1)."""
    paid = {**cob, "status": "CONCLUIDA", "revisao": 1, "atualizado_em": paid_at}
    return paid, make_pix(cob, paid_at)


def remove_cob(cob, removed_at):
    """Devolve a cobrança removida (revisão 1), pela loja ou pelo PSP."""
    if random.random() < SHARE_REMOVED_BY_PSP:
        status = "REMOVIDA_PELO_PSP"
    else:
        status = "REMOVIDA_PELO_USUARIO_RECEBEDOR"
    return {**cob, "status": status, "revisao": 1, "atualizado_em": removed_at}


def refund_delay_seconds():
    """No stream, a devolução é pedida de 1 h a 48 h depois do pix.

    (No backfill vai até 15 dias; no stream, com o relógio acelerado, isso
    levaria horas reais para aparecer.)
    """
    return 3600 + random.random() * 47 * 3600


def settle_delay_seconds():
    """Tempo até a devolução ser liquidada: de 5 s a 60 s."""
    return 5 + random.random() * 55


def open_devolucao(pix, requested_at):
    """Devolução recém-pedida: EM_PROCESSAMENTO, ainda sem liquidação."""
    return {
        "end_to_end_id": pix["end_to_end_id"],
        "id": "dev" + uuid.uuid4().hex[:10],
        # rtr_id = D + ISPB do pix (8) + aaaammddhhmm (12) + 11 caracteres = 32
        "rtr_id": (
            "D" + pix["end_to_end_id"][1:9]
            + compact_time(requested_at)
            + uuid.uuid4().hex[:11]
        ),
        "valor": refund_amount(pix),
        "natureza": "ORIGINAL",
        "descricao": None,
        "horario_solicitacao": requested_at,
        "horario_liquidacao": None,
        "status": "EM_PROCESSAMENTO",
        "motivo": None,
        "criado_em": requested_at,
        "atualizado_em": requested_at,
    }


def settle_devolucao(devolucao, settled_at):
    """Fecha a devolução: DEVOLVIDO (com liquidação) ou NAO_REALIZADO."""
    if random.random() < PROBABILITY_REFUND_FAILED:
        return {
            **devolucao,
            "status": "NAO_REALIZADO",
            "motivo": "Saldo insuficiente",
            "atualizado_em": settled_at,
        }
    return {
        **devolucao,
        "status": "DEVOLVIDO",
        "horario_liquidacao": settled_at,
        "atualizado_em": settled_at,
    }
