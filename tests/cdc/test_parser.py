import pytest

from paystream_lab.cdc.parser import parse_change

LINHA_COB = (
    "table public.cob: INSERT: txid[text]:'ef9a1f94ebf54a5885f2667b9c5b773c' "
    "revisao[integer]:1 status[text]:'CONCLUIDA' "
    "chave[character varying]:'3f2b8a10-5c4d-4e7a-9b1f-000000000003' "
    "calendario_criacao[timestamp with time zone]:'2026-12-07 07:05:19.375991+00' "
    "calendario_expiracao[integer]:86400 valor_original[numeric]:109.65 "
    "solicitacao_pagador[character varying]:null "
    "criado_em[timestamp with time zone]:'2026-12-07 07:05:19.375991+00' "
    "atualizado_em[timestamp with time zone]:'2026-12-07 07:05:19.375991+00'"
)

LINHA_PIX = (
    "table public.pix: INSERT: "
    "end_to_end_id[character]:'E10000005202612070705093630213ee' "
    "txid[text]:'ef9a1f94ebf54a5885f2667b9c5b773c' valor[numeric]:109.65 "
    "horario[timestamp with time zone]:'2026-12-07 07:05:19.375991+00' "
    "chave[character varying]:'3f2b8a10-5c4d-4e7a-9b1f-000000000003' "
    "info_pagador[character varying]:null "
    "criado_em[timestamp with time zone]:'2026-12-07 07:05:19.375991+00' "
    "atualizado_em[timestamp with time zone]:'2026-12-07 07:05:19.375991+00'"
)


def test_begin_e_commit_viram_none():
    assert parse_change("BEGIN 941") is None
    assert parse_change("COMMIT 941") is None


def test_insert_em_cob():
    evento = parse_change(LINHA_COB)

    assert evento["op"] == "INSERT"
    assert evento["table"] == "cob"
    assert evento["data"]["revisao"] == 1
    assert evento["data"]["status"] == "CONCLUIDA"
    assert evento["data"]["calendario_expiracao"] == 86400
    assert evento["data"]["valor_original"] == "109.65"
    assert evento["data"]["solicitacao_pagador"] is None
    assert len(evento["data"]) == 10


def test_insert_em_pix():
    evento = parse_change(LINHA_PIX)

    assert evento["table"] == "pix"
    assert evento["data"]["end_to_end_id"] == "E10000005202612070705093630213ee"
    assert evento["data"]["valor"] == "109.65"
    assert evento["data"]["info_pagador"] is None
    assert len(evento["data"]) == 8


def test_aspa_escapada_no_texto():
    linha = "table public.pix: INSERT: info_pagador[character varying]:'it''s ok'"

    assert parse_change(linha)["data"]["info_pagador"] == "it's ok"


def test_operacao_nao_suportada():
    with pytest.raises(ValueError):
        parse_change("table public.cob: UPDATE: old-key: id[integer]:1")


def test_linha_desconhecida():
    with pytest.raises(ValueError):
        parse_change("isto nao e uma linha do test_decoding")
