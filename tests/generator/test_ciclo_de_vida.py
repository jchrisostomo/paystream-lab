import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import sale

AGORA = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


def nova_cob(seed=1):
    random.seed(seed)
    return sale.make_cob(AGORA, 1)


def test_cob_nasce_ativa_revisao_zero():
    cob = nova_cob()
    assert cob["status"] == "ATIVA"
    assert cob["revisao"] == 0


def test_pagamento_conclui_cob_e_gera_pix():
    cob = nova_cob()
    paga, pix = sale.pay_cob(cob, AGORA + timedelta(minutes=5))
    assert paga["status"] == "CONCLUIDA"
    assert paga["revisao"] == 1
    assert paga["atualizado_em"] == pix["horario"]
    assert pix["txid"] == cob["txid"]
    assert cob["status"] == "ATIVA"  # o original não é alterado


def test_remocao_define_status_e_revisao():
    cob = nova_cob()
    status = set()
    for seed in range(200):
        random.seed(seed)
        removida = sale.remove_cob(cob, AGORA)
        assert removida["revisao"] == 1
        status.add(removida["status"])
    assert status == {"REMOVIDA_PELO_PSP", "REMOVIDA_PELO_USUARIO_RECEBEDOR"}


def test_prazos_dentro_dos_limites():
    random.seed(0)
    for _ in range(500):
        assert 10 <= sale.seconds_to_react() <= sale.MAX_REACTION_SECONDS
        assert 3600 <= sale.refund_delay_seconds() <= 48 * 3600
        assert 5 <= sale.settle_delay_seconds() <= 60


def test_devolucao_abre_em_processamento():
    cob = nova_cob()
    _, pix = sale.pay_cob(cob, AGORA)
    dev = sale.open_devolucao(pix, AGORA + timedelta(hours=2))
    assert dev["status"] == "EM_PROCESSAMENTO"
    assert dev["horario_liquidacao"] is None
    assert Decimal("0.01") <= dev["valor"] <= pix["valor"]


def test_devolucao_fecha_devolvida_ou_nao_realizada():
    cob = nova_cob()
    _, pix = sale.pay_cob(cob, AGORA)
    dev = sale.open_devolucao(pix, AGORA)
    fim = AGORA + timedelta(seconds=30)
    vistos = set()
    for seed in range(300):
        random.seed(seed)
        r = sale.settle_devolucao(dev, fim)
        vistos.add(r["status"])
        assert r["atualizado_em"] == fim
        if r["status"] == "DEVOLVIDO":
            assert r["horario_liquidacao"] == fim and r["motivo"] is None
        else:
            assert r["horario_liquidacao"] is None and r["motivo"]
    assert vistos == {"DEVOLVIDO", "NAO_REALIZADO"}
    assert dev["status"] == "EM_PROCESSAMENTO"


def test_draw_outcome_proporcoes():
    random.seed(42)
    n = 20000
    cont = {"paid": 0, "active": 0, "removed": 0}
    for _ in range(n):
        cont[sale.draw_outcome()] += 1
    assert abs(cont["paid"] / n - 0.90) < 0.01
    assert abs(cont["active"] / n - 0.07) < 0.01
    assert abs(cont["removed"] / n - 0.03) < 0.01
