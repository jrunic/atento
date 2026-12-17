"""Linha de comando: `python3 -m atento tick`."""
import argparse
import datetime
import json
import os
import sys

from . import configuracao, estado as est, trilha
from .bordas import Prazo, Reais
from .erros import ErroAtento
from .tick import Bordas, tick


def main(argv=None):
    ap = argparse.ArgumentParser(prog="atento")
    sub = ap.add_subparsers(dest="comando", required=True)
    t = sub.add_parser("tick", help="roda um Tick: decide e registra e, com `enviar = true` na configuração do Grupo, envia")
    t.add_argument("--diretorio", help="diretório de configuração, com um arquivo TOML por Grupo")
    t.add_argument("--agora", help="instante em ISO 8601, para teste")
    a = ap.parse_args(argv)
    try:
        try:
            diretorio = a.diretorio or configuracao.diretorio_de_configuracao()
            entradas = configuracao.listar_grupos(diretorio)
            if len(entradas) > 1:  # até a task que percorre vários Grupos
                raise ErroAtento(f"esta versão atende um Grupo por diretório; há {len(entradas)} em {diretorio}")
            if entradas[0]["erro"]:
                raise entradas[0]["erro"]
            cfg = entradas[0]["cfg"]
        except ErroAtento:
            if est.parada_presente(est.arquivo_de_parada_global()):  # a Parada global vence o erro de configuração
                print("parado=emergencia")
                return 0
            raise
        agora = int(datetime.datetime.fromisoformat(a.agora.replace("Z", "+00:00")).timestamp() * 1000) \
            if a.agora else int(datetime.datetime.now().timestamp() * 1000)
        pasta = est.diretorio_de_estado(cfg)
        arquivo_estado = os.path.join(pasta, "estado.json")
        try:
            estado = est.carregar_estado(arquivo_estado)
        except ErroAtento:
            if est.parada_presente(est.arquivo_de_parada_global()) or est.parada_presente(est.arquivo_de_parada(cfg)):
                print("parado=emergencia")  # a Parada vence o estado ilegível
                return 0
            raise
        reais = Reais(cfg, estado, Prazo(cfg["prazo_total_s"]), agora)
        arquivo_trilha = os.path.join(pasta, "decisoes.jsonl")
        os.makedirs(pasta, mode=0o700, exist_ok=True)
        trilha.podar_trilha(arquivo_trilha, datetime.datetime.fromtimestamp(agora / 1000, datetime.timezone.utc),
                            dias=cfg["retencao_trilha_dias"])
        bordas = Bordas(
            verificar=reais.verificar, ponto_de_partida=reais.ponto_de_partida, diario=reais.diario,
            janela=reais.janela, nomes=reais.nomes, consultar=reais.consultar, arquivar=reais.arquivar,
            gravar=lambda e: est.gravar_estado(arquivo_estado, e), regras=reais.regras,
            registrar=trilha.registrar_em(arquivo_trilha),
            enviar=reais.enviar, confirmar=reais.confirmar, parado=reais.parado)
        relato = tick(cfg, estado, bordas, agora)
        if relato["parado"]:
            print("parado=emergencia")
            return 0
        # Tick ocioso não escreve nada. Só contagens: o texto das decisões vai para a Trilha, não para o log.
        if (relato["candidatas"] or relato["descartadas"] or relato["expiradas"] or relato["reiniciou"]
                or relato["enviadas"] or relato["limite"] or relato["retomada"]
                or relato["edicoes_ignoradas"]):
            print(json.dumps({**relato, "descartadas": len(relato["descartadas"])}, ensure_ascii=False))
        return 0
    except ErroAtento as e:
        print(f"atento: {e}", file=sys.stderr)
        return 1
