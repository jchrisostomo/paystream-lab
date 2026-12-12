{#
  View sobre os arquivos JSON do bronze (equivalente ao CREATE EXTERNAL TABLE
  do Athena). Os dados continuam no S3; a view guarda so a definicao.
  filename=true acrescenta a coluna "filename" com o caminho de cada arquivo.
#}
{% macro create_bronze_view() %}
    create or replace view main.bronze_cdc_events as
    select *
    from read_json(
        's3://datalake-bronze/cdc/**/*',
        format = 'newline_delimited',
        filename = true,
        columns = {
            'op': 'VARCHAR',
            'table': 'VARCHAR',
            'data': 'JSON',
            'lsn': 'VARCHAR',
            'xid': 'VARCHAR'
        }
    )
{% endmacro %}
