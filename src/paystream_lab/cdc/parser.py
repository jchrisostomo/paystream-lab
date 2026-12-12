import re

CABECALHO = re.compile(r"table (\w+)\.(\w+): (\w+): ")
COLUNA = re.compile(r"(\w+)\[([^\]]+)\]:(?:'((?:[^']|'')*)'|(\S+))")

TIPOS_INTEIROS = {"smallint", "integer", "bigint"}
OPERACOES = {"INSERT", "UPDATE"}

def converter(tipo, entre_aspas, solto):
    if entre_aspas is not None:
        return entre_aspas.replace("''", "'")
    if solto == "null":
        return None
    if tipo in TIPOS_INTEIROS:
        return int(solto)
    return solto


def parse_change(linha):
    if linha.startswith(("BEGIN", "COMMIT")):
        return None

    cabecalho = CABECALHO.match(linha)
    if cabecalho is None:
        raise ValueError(f"linha não reconhecida: {linha!r}")

    schema, tabela, op = cabecalho.groups()
    if op not in OPERACOES:
        raise ValueError(f"operação não suportada: {op}")

    dados = {}
    pos = cabecalho.end()
    while pos < len(linha):
        m = COLUNA.match(linha, pos)
        if m is None:
            raise ValueError(f"coluna não reconhecida em {linha[pos:pos + 40]!r}")
        nome, tipo, entre_aspas, solto = m.groups()
        dados[nome] = converter(tipo, entre_aspas, solto)
        pos = m.end()
        if pos < len(linha) and linha[pos] == " ":
            pos += 1

    return {"op": op, "table": tabela, "data": dados}
