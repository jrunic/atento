"""O comando `repetir-dia`: lê um dia do malote e mostra o que o Atento teria decidido. Não envia e não grava."""
import datetime
import hashlib
import json
import os
import sys

from . import configuracao, estado as est, relato_repeticao
from .alternativa import conferir_alternativa, diferencas
from .bordas import Prazo, ReaisRepeticao, listar_workspaces
from .erros import ErroAtento
from .grupos import conferir_workspace
from .repeticao import DIVERGENCIAS_DO_TICK, BordasRepeticao, repetir

PRAZO_DA_LEITURA_S = 24 * 3600  # o prazo total do Tick não vale: o dia pode levar minutos de consultas


def _inicio_do_dia(dia, fuso):
    try:
        d = datetime.date.fromisoformat(dia)
    except ValueError:
        raise ErroAtento("--dia deve ser AAAA-MM-DD")
    tz = datetime.timezone(datetime.timedelta(hours=fuso))
    return int(datetime.datetime(d.year, d.month, d.day, tzinfo=tz).timestamp() * 1000)


def _hash(caminho):
    """Início do hash do arquivo, ou None se não existe: identifica a configuração que a repetição usou."""
    try:
        with open(caminho, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:12]
    except OSError:
        return None


def _identificacao(arquivo, cfg):
    return {"arquivo": _hash(arquivo), "regras": _hash(os.path.join(cfg["pasta"], cfg["regras"])),
            "contexto": _hash(os.path.join(cfg["pasta"], "CONTEXTO.md"))}


def _parada(cfg):
    return est.parada_presente(est.arquivo_de_parada_global()) or est.parada_presente(est.arquivo_de_parada(cfg))


def _bordas(leitor):
    return BordasRepeticao(consultar=leitor.consultar, nomes=leitor.nomes, regras=leitor.regras,
                           arquivar=leitor.arquivar, parado=leitor.parado)


def _bordas_lidas(leitor):
    """As bordas da repetição com os nomes e as regras já lidos: cada consulta usa a cópia, sem reler."""
    nomes, regras = leitor.nomes(), leitor.regras()
    return BordasRepeticao(consultar=leitor.consultar, nomes=lambda: nomes, regras=lambda: regras,
                           arquivar=leitor.arquivar, parado=leitor.parado)


def executar(a):
    """Devolve (código de saída, linhas da saída). Erro de uso ou de leitura levanta ErroAtento: sem relato parcial."""
    cfg = configuracao.carregar_configuracao(a.arquivo)
    alt = None
    if a.alternativa:
        alt = configuracao.carregar_configuracao(a.alternativa)
        conferir_alternativa(cfg, alt)
    com_modelo = not a.sem_modelo
    janela_min = min(cfg["janela_min"], alt["janela_min"] if alt else cfg["janela_min"])
    if a.passo > janela_min:
        raise ErroAtento(f"--passo ({a.passo} min) maior que a Janela (janela_min = {janela_min} min): mensagens "
                         "entrariam e sairiam da Janela sem serem vistas")
    if com_modelo and _parada(cfg):
        raise ErroAtento("a Parada de Emergência está presente: a repetição não consulta o modelo "
                         "(use a opção sem modelo para ver só os Gatilhos)")
    fuso = cfg["fuso_horas"] if a.fuso is None else a.fuso
    ini = _inicio_do_dia(a.dia, fuso)
    fim = ini + 24 * 3600 * 1000
    passo = a.passo * 60000
    agora = int(datetime.datetime.now().timestamp() * 1000)
    estado = {}  # só o cache dos nomes, em memória: a repetição não lê nem grava o estado do Grupo
    leitor = ReaisRepeticao(cfg, estado, Prazo(PRAZO_DA_LEITURA_S), agora)
    leitor.verificar()
    janela = max(cfg["janela_min"], alt["janela_min"] if alt else 0)
    mensagens = leitor.dia(ini - janela * 60000, fim)
    base_previa = repetir(cfg, mensagens, ini, fim, None, passo, com_modelo=False, fuso_horas=fuso)
    if not base_previa["mensagens_lidas"]:
        raise ErroAtento(f"o Acervo não tem mensagens neste dia ({a.dia})")
    alt_previa = repetir(alt, mensagens, ini, fim, None, passo, com_modelo=False, fuso_horas=fuso) if alt else None
    consultas = base_previa["consultas_previstas"] + (alt_previa["consultas_previstas"] if alt else 0)
    # a identificação é a dos arquivos no momento da leitura única: o que mudar durante o dia não entra no relato
    ident_base = _identificacao(a.arquivo, cfg)
    ident_alt = _identificacao(a.alternativa, alt) if alt else None
    if com_modelo:
        conferir_workspace(cfg, listar_workspaces(Prazo(30)))
        print(f"atento: a repetição faz {consultas} consulta(s) ao modelo", file=sys.stderr)
        # nomes e regras se leem uma vez, antes da primeira consulta das duas repetições: falha aqui não deixa
        # consulta feita, e o que mudar depois (regras apagadas, lista relida) não derruba o dia
        bordas_base = _bordas_lidas(leitor)
        bordas_alt = _bordas_lidas(ReaisRepeticao(alt, estado, Prazo(PRAZO_DA_LEITURA_S), agora)) if alt else None
        base = repetir(cfg, mensagens, ini, fim, bordas_base, passo, fuso_horas=fuso)
        relato_alt = repetir(alt, mensagens, ini, fim, bordas_alt, passo, fuso_horas=fuso) if alt else None
    else:
        base, relato_alt = base_previa, alt_previa
    completo = {"dia": a.dia, "fuso": fuso, "grupo": cfg["nome"], "limite": cfg["max_respostas_hora"],
                "configuracao": ident_base, "base": base, "alternativa": relato_alt,
                "divergencias": diferencas(base, relato_alt) if alt else None,
                "divergencias_do_tick": list(DIVERGENCIAS_DO_TICK)}
    if alt:
        completo["configuracao_alternativa"] = ident_alt
    falhou = base["falhas"] or base["parada"] or (relato_alt and (relato_alt["falhas"] or relato_alt["parada"]))
    saida = [json.dumps(completo, ensure_ascii=False, indent=1)] if a.json else relato_repeticao.texto(completo)
    return (1 if falhou else 0), saida
