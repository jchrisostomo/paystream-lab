-- Um evento CDC por linha, com nomes padronizados e a hora da particao do arquivo.
-- Ainda nao deduplica nem tipa as colunas de "data": isso e trabalho da silver.

with eventos as (

    select
        "table"     as tabela,
        op          as operacao,
        lsn,
        xid::bigint as xid,
        data,
        filename    as arquivo
    from {{ source('bronze', 'cdc_events') }}

)

select
    tabela,
    operacao,
    lsn,
    -- lsn com 8 digitos hex por lado: a ordem alfabetica vira a ordem numerica
    lpad(split_part(lsn, '/', 1), 8, '0') || lpad(split_part(lsn, '/', 2), 8, '0') as lsn_ordenavel,
    xid,
    data,
    arquivo,
    -- o Firehose grava em cdc/AAAA/MM/DD/HH/ (UTC): serve de marca d'agua no incremental
    strptime(
        regexp_extract(arquivo, 'cdc/(\d{4}/\d{2}/\d{2}/\d{2})/', 1),
        '%Y/%m/%d/%H'
    ) as particao_hora_utc

from eventos
