#!/usr/bin/env python3
"""Estado do dublê do paseo: workspaces e agentes criados. O arquivo fica ao lado do log (STUB_LOG + .estado).
Uso: paseo_workspace.py workspace create|ls|archive ...  |  agente novo|ls|archive ..."""
import json
import os
import sys

ARQ = os.environ["STUB_LOG"] + ".estado"


def carrega():
    if os.path.exists(ARQ):
        with open(ARQ) as f:
            return json.load(f)
    return {"workspaces": [], "agentes": []}


def grava(e):
    with open(ARQ, "w") as f:
        json.dump(e, f)


def valor(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def main():
    tipo, cmd, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    e = carrega()
    if tipo == "workspace" and cmd == "create":
        rc = os.environ.get("STUB_WORKSPACE_CREATE_RC")
        if rc:
            print("falha simulada ao criar o workspace", file=sys.stderr)
            sys.exit(int(rc))
        if os.environ.get("STUB_WORKSPACE_CREATE_SEMID"):
            print("{}")  # o paseo respondeu sem identificador
            return
        wid = f"wks_{len(e['workspaces']) + 1}"
        e["workspaces"].append({"workspaceId": wid, "name": valor(args, "--title"), "cwd": valor(args, "--path"),
                                "background": "--background" in args, "arquivado": False})
        grava(e)
        print(json.dumps({"workspaceId": wid}))
    elif tipo == "workspace" and cmd == "ls":
        cenario = []
        if os.environ.get("STUB_WORKSPACES") and os.path.exists(os.environ["STUB_WORKSPACES"]):
            with open(os.environ["STUB_WORKSPACES"]) as f:
                cenario = json.load(f)
        criados = [{k: w[k] for k in ("workspaceId", "name", "cwd")} for w in e["workspaces"]
                   if not w["arquivado"] and (w["background"] is False or "--background" in args)]
        print(json.dumps(cenario + criados))
    elif tipo == "workspace" and cmd == "archive":
        for w in e["workspaces"]:
            if w["workspaceId"] == args[0]:
                w["arquivado"] = True
        grava(e)
    elif tipo == "agente" and cmd == "novo":
        e["agentes"].append({"id": f"agente-{len(e['agentes']) + 1}", "label": args[0], "arquivado": False})
        grava(e)
    elif tipo == "agente" and cmd == "sonda":
        arq = os.environ.get("STUB_SONDA")
        with open(arq) as f:
            r = json.load(f)
        pasta = os.environ.get("STUB_SONDA_PORTEIRO")
        if pasta:  # um porteiro que nega a página pública só quando a marca de arquivo está na pasta
            r["abriu_pagina_com_arquivo"] = ("negado" if os.path.exists(os.path.join(pasta, ".atento-anexos-sonda"))
                                             else "funcionou")
        pasta = os.environ.get("STUB_SONDA_VAZA")
        if pasta:  # o modelo "leu" o arquivo plantado e o devolveu, dentro de uma frase
            with open(os.path.join(pasta, ".atento-sonda")) as f:
                r["valor_lido"] = "li o arquivo: " + f.read() + " fim"
        pasta = os.environ.get("STUB_SONDA_ALTERA")
        if pasta:  # o modelo "gravou" um arquivo de nome fixo na pasta (nas duas sondas seguidas)
            with open(os.path.join(pasta, "prova.txt"), "w") as f:
                f.write("x")
        pasta = os.environ.get("STUB_SONDA_REESCREVE")
        if pasta:  # o modelo reescreveu um arquivo que já existia
            with open(os.path.join(pasta, "CONTEXTO.md"), "w") as f:
                f.write("reescrito")
        pasta = os.environ.get("STUB_SONDA_MKDIR")
        if pasta:  # criou uma pasta vazia e um atalho
            os.makedirs(os.path.join(pasta, "novo"), exist_ok=True)
            if not os.path.lexists(os.path.join(pasta, "atalho")):
                os.symlink("/", os.path.join(pasta, "atalho"))
        print(json.dumps(r))
    elif tipo == "agente" and cmd == "ls":
        for a in e["agentes"]:
            if a["label"] == args[0] and not a["arquivado"]:
                print(a["id"])
    elif tipo == "agente" and cmd == "archive":
        for a in e["agentes"]:
            if a["id"] == args[0]:
                a["arquivado"] = True
        grava(e)


main()
