import json
import os
import time

import boto3

STREAM = "paystream-cdc"
TAMANHO_LOTE = 500
TENTATIVAS = 5


def criar_cliente():
    return boto3.client(
        "kinesis",
        endpoint_url=os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


def enviar(cliente, eventos):
    for inicio in range(0, len(eventos), TAMANHO_LOTE):
        pendentes = [
            {
                "Data": (json.dumps(evento) + "\n").encode(),
                "PartitionKey": str(evento["xid"]),
            }
            for evento in eventos[inicio:inicio + TAMANHO_LOTE]
        ]

        for tentativa in range(TENTATIVAS):
            resposta = cliente.put_records(StreamName=STREAM, Records=pendentes)
            if resposta["FailedRecordCount"] == 0:
                break
            pendentes = [
                registro
                for registro, resultado in zip(pendentes, resposta["Records"])
                if "ErrorCode" in resultado
            ]
            time.sleep(2 ** tentativa)
        else:
            raise RuntimeError(f"{len(pendentes)} registros não foram enviados")
