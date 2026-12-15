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
    t = sub.add_parser("tick", help="roda um Tick em dry-run: decide e registra, sem enviar nada")
    t.add_argument("--diretorio", help="diretório de configuração, com um arquivo TOML por Grupo")
    t.add_argument("--agora", help="instante em ISO 8601, para teste")
    a = ap.parse_args(argv)
    try:
        cfg = configuracao.carregar_do_diretorio(a.diretorio or configuracao.diretorio_de_configuracao())
        agora = int(datetime.datetime.fromisoformat(a.agora.replace("Z", "+00:00")).timestamp() * 1000) \
            if a.agora else int(datetime.datetime.now().timestamp() * 1000)
        pasta = est.diretorio_de_estado(cfg)
        arquivo_estado = os.path.join(pasta, "estado.json")
        estado = est.carregar_estado(arquivo_estado)
        reais = Reais(cfg, estado, Prazo(cfg["prazo_total_s"]), agora)
        arquivo_trilha = os.path.join(pasta, "decisoes.jsonl")
        os.makedirs(pasta, mode=0o700, exist_ok=True)
        trilha.podar_trilha(arquivo_trilha, datetime.datetime.fromtimestamp(agora / 1000, datetime.timezone.utc),
                            dias=cfg["retencao_trilha_dias"])
        bordas = Bordas(
            verificar=reais.verificar, ponto_de_partida=reais.ponto_de_partida, diario=reais.diario,
            janela=reais.janela, nomes=reais.nomes, consultar=reais.consultar, arquivar=reais.arquivar,
            gravar=lambda e: est.gravar_estado(arquivo_estado, e), regras=reais.regras,
            registrar=trilha.registrar_em(arquivo_trilha))
        relato = tick(cfg, estado, bordas, agora)
        # Tick ocioso não escreve nada. Só contagens: o texto das decisões vai para a Trilha, não para o log.
        if relato["candidatas"] or relato["descartadas"] or relato["expiradas"] or relato["reiniciou"]:
            print(json.dumps({**relato, "descartadas": len(relato["descartadas"])}, ensure_ascii=False))
        return 0
    except ErroAtento as e:
        print(f"atento: {e}", file=sys.stderr)
        return 1
