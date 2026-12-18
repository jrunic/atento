"""Parte do dublê do malote: `mensagens` com `--desde`, `--ate`, `--limite` e `--antes`, como a rota real.

Uso: malote_dia.py ARQUIVO_DE_MENSAGENS mensagens --conversa ... (os argumentos do malote). Exige `--ordem cronologica`
em toda página (o padrão da rota muda com o cursor), filtra pelo intervalo inclusivo, pagina e devolve `proximo` quando
a página vem cheia, inclusive quando o total é múltiplo do tamanho da página (a leitura seguinte vem vazia).
"""
import base64
import datetime
import json
import sys


def valor(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def ms(texto):
    return int(datetime.datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
               .timestamp() * 1000)


arquivo, args = sys.argv[1], sys.argv[2:]
if valor(args, "--ordem") != "cronologica" or valor(args, "--limite") is None:
    print("uso errado: a ordem e o limite são obrigatórios", file=sys.stderr)
    sys.exit(6)
with open(arquivo) as f:
    todas = json.load(f)["mensagens"]
de, ate, limite = ms(valor(args, "--desde")), ms(valor(args, "--ate")), int(valor(args, "--limite"))
todas = sorted((m for m in todas if de <= m["ocorridaEm"] <= ate), key=lambda m: m["ocorridaEm"])
inicio = 0
if valor(args, "--antes"):
    try:
        inicio = int(base64.urlsafe_b64decode(valor(args, "--antes")).decode())
    except ValueError:
        print("cursor inválido", file=sys.stderr)
        sys.exit(6)
pagina = todas[inicio:inicio + limite]
saida = {"mensagens": pagina}
if len(pagina) >= limite:
    saida["proximo"] = base64.urlsafe_b64encode(str(inicio + limite).encode()).decode()
print(json.dumps(saida))
