"""Linha de comando: `python3 -m atento tick`."""
import argparse
import datetime
import os
import sys

from . import configuracao, estado as est, trilha
from . import conversao
from .bordas import Prazo, Reais, listar_workspaces
from .erros import ErroAtento
from .grupos import conferir_workspace, percorrer
from .limite_total import LimiteTotal
from . import repetir_dia
from .tick import Bordas, tick


class _Workspaces:
    """A listagem de workspaces do Paseo, feita uma vez por Tick: o resultado, ou o erro, vale para todos os Grupos."""

    def __init__(self):
        self._feito, self._valor, self._erro = False, None, None

    def __call__(self):
        if not self._feito:
            try:
                self._valor = listar_workspaces(Prazo(30))
            except ErroAtento as e:
                self._erro = e
            self._feito = True
        if self._erro:
            raise self._erro
        return self._valor


def _rodar_grupo(cfg, teto_total, agora, workspaces):
    """O Tick de um Grupo, com as Bordas reais. Devolve o relato; `{"parado": True}` quando a Parada de Emergência
    vence um estado ilegível (nem o estado se lê sob a Parada)."""
    pasta = est.diretorio_de_estado(cfg)
    arquivo_estado = os.path.join(pasta, "estado.json")
    try:
        estado = est.carregar_estado(arquivo_estado)
    except ErroAtento:
        if est.parada_presente(est.arquivo_de_parada_global()) or est.parada_presente(est.arquivo_de_parada(cfg)):
            return {"parado": True}  # a Parada vence o estado ilegível
        raise
    prazo = Prazo(cfg["prazo_total_s"])
    reais = Reais(cfg, estado, prazo, agora)
    arquivo_trilha = os.path.join(pasta, "decisoes.jsonl")
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    trilha.podar_trilha(arquivo_trilha, datetime.datetime.fromtimestamp(agora / 1000, datetime.timezone.utc),
                        dias=cfg["retencao_trilha_dias"])
    total = LimiteTotal(est.diretorio_base_de_estado(), teto_total, prazo.restante) if cfg["enviar"] else None
    bordas = Bordas(
        verificar=reais.verificar, ponto_de_partida=reais.ponto_de_partida, diario=reais.diario,
        janela=reais.janela, nomes=reais.nomes, consultar=reais.consultar, arquivar=reais.arquivar,
        gravar=lambda e: est.gravar_estado(arquivo_estado, e), regras=reais.regras,
        registrar=trilha.registrar_em(arquivo_trilha),
        enviar=reais.enviar, confirmar=reais.confirmar, parado=reais.parado,
        conferir=lambda: conferir_workspace(cfg, workspaces()), total=total,
        anexos=reais.anexos if cfg["anexos"] else None, limpar_anexos=reais.limpar_anexos)
    return tick(cfg, estado, bordas, agora)


def _varrer_anexos():
    """Apaga o que um Tick morto no meio (kill, queda) deixou nas pastas de anexos de todos os Grupos, antes de validar
    qualquer configuração: um Grupo que virou inválido, ou que deixou de ligar `anexos`, não pode guardar arquivo."""
    base = est.diretorio_base_de_estado()
    try:
        grupos = os.listdir(base)
    except OSError:
        return
    for nome in grupos:
        for falhou in conversao.esvaziar(os.path.join(base, nome, "anexos")):
            print(f"atento: grupo {nome}: não apagou {falhou} da pasta de anexos", file=sys.stderr)


def _repetir_dia(a):
    if a.passo < 1:
        print("atento: --passo deve ser um número de minutos maior que zero", file=sys.stderr)
        return 2
    try:
        codigo, saida = repetir_dia.executar(a)
    except ErroAtento as e:
        print(f"atento: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # o que o Atento não previu: só se diz o tipo, o texto do Grupo não vai ao erro
        print(f"atento: erro inesperado ({type(e).__name__})", file=sys.stderr)
        return 1
    for linha in saida:
        print(linha)
    return codigo


def construir_parser():
    ap = argparse.ArgumentParser(prog="atento")
    sub = ap.add_subparsers(dest="comando", required=True)
    t = sub.add_parser("tick", help="roda um Tick sobre todos os Grupos: decide e registra e, com `enviar = true` "
                                    "na configuração do Grupo, envia")
    t.add_argument("--diretorio", help="diretório de configuração, com um arquivo TOML por Grupo")
    t.add_argument("--agora", help="instante em ISO 8601, para teste")
    r = sub.add_parser("repetir-dia", help="repete um dia passado de um Grupo e mostra o que o Atento teria decidido: "
                                           "não envia e não grava nada")
    r.add_argument("arquivo", help="arquivo de configuração do Grupo")
    r.add_argument("--dia", required=True, help="o dia a repetir, AAAA-MM-DD, no fuso do Grupo")
    r.add_argument("--alternativa", help="arquivo de configuração alternativo do mesmo Grupo, aplicado ao mesmo dia")
    r.add_argument("--sem-modelo", action="store_true", help="só os Gatilhos e as Candidatas, sem consultar o modelo")
    r.add_argument("--fuso", type=float, help="horas de diferença para UTC; padrão: o `fuso_horas` do Grupo")
    r.add_argument("--passo", type=int, default=1, help="minutos entre um passo e o seguinte (padrão 1)")
    r.add_argument("--json", action="store_true", help="relato em JSON")
    return ap


def main(argv=None):
    a = construir_parser().parse_args(argv)
    if a.comando == "repetir-dia":
        return _repetir_dia(a)
    agora = int(datetime.datetime.fromisoformat(a.agora.replace("Z", "+00:00")).timestamp() * 1000) \
        if a.agora else int(datetime.datetime.now().timestamp() * 1000)
    _varrer_anexos()
    workspaces = _Workspaces()
    codigo, saida, erro = percorrer(
        a.diretorio or configuracao.diretorio_de_configuracao(),
        lambda cfg, teto: _rodar_grupo(cfg, teto, agora, workspaces),
        lambda: est.parada_presente(est.arquivo_de_parada_global()))
    # Tick ocioso não escreve nada. Só contagens: o texto das decisões vai para a Trilha, não para o log.
    for linha in saida:
        print(linha)
    for linha in erro:
        print(linha, file=sys.stderr)
    return codigo
