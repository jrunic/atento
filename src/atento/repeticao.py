"""Repetir um dia: a lógica do Tick sobre as mensagens de um dia passado, com relógio simulado.

Não envia e não grava: recebe só as Bordas da repetição (leitura e consulta ao modelo). O estado é em memória,
semeado com as mensagens anteriores ao início do dia como vistas (servem de Janela, nunca de Candidata).
"""
import bisect
import datetime
from dataclasses import dataclass
from typing import Callable

from .classificacao import e_propria, tipo_de_provocacao
from .erros import ErroAtento
from .plano import classificar_decisao, esquema_da_decisao, montar_pedido, planejar, sem_cpf

FALA_DE_ENTAO_MS = 120000
TRUNCA = 200
LACUNA_MS = 3 * 3600 * 1000
MOTIVO_PARADA = "parada de emergência"
# onde a repetição difere do Tick (o relato e o guia as declaram)
DIVERGENCIAS_DO_TICK = (
    "sem Cursor nem Diário: a ordem é a de ocorrência, e o que chegou ao Acervo muito depois de acontecer não se distingue",
    "o texto de cada mensagem é o de hoje (edição incluída), não o que existia na hora",
    "os Limites do Grupo e Total não cortam: só se marcam as horas em que o Limite do Grupo seria passado",
    "a leitura do dia não tem o limite de 500 mensagens da Janela do Tick",
    "consulta que falha não é repetida: a Candidata fica sem decisão",
    "sem semeadura nem retomada de Parada",
    "a Janela do modelo não leva a fala da Persona posterior à Candidata mais antiga do Lote",
    "os anexos não se reproduzem: o arquivo de hoje não é o do dia, então nada é baixado nem entregue ao modelo",
)


@dataclass
class BordasRepeticao:
    """O que a repetição pode fazer com o mundo: consultar o modelo, ler os nomes e as regras do Grupo, arquivar o
    agente descartável e saber se há Parada. Não tem enviar, gravar, registrar nem Limite Total: por construção."""
    consultar: Callable  # (pedido, esquema) -> Decisão (dict)
    nomes: Callable      # () -> {autorId: nome}
    regras: Callable     # () -> (regras, contexto)
    arquivar: Callable   # () -> None
    parado: Callable     # () -> bool


def _truncar(texto):
    return sem_cpf(texto)[:TRUNCA]


def _fala_de_entao(cfg, todas, i):
    """A Persona falou até 2 minutos depois de todas[i]? É o que ela fez na época."""
    base = todas[i]["ocorridaEm"]
    for j in range(i + 1, len(todas)):
        q = todas[j]
        if q["ocorridaEm"] - base > FALA_DE_ENTAO_MS:
            return False
        if q["ocorridaEm"] > base and e_propria(cfg, q):
            return True
    return False


def _cobertura(dia, ini_ms, fim_ms):
    instantes = [m["ocorridaEm"] for m in dia]
    pontos = [ini_ms] + instantes + [fim_ms]
    lacunas = [(a, b) for a, b in zip(pontos, pontos[1:]) if b - a > LACUNA_MS]
    return {"mensagens_lidas": len(dia), "primeira_ms": instantes[0] if instantes else None,
            "ultima_ms": instantes[-1] if instantes else None, "lacunas": lacunas}


def _modelo(cfg, plano, bordas, agora_ms, parou):
    """A consulta de um passo: (Decisão classificada, motivo de não ter decisão). Só uma das duas é não nula."""
    if parou or bordas.parado():
        return None, MOTIVO_PARADA
    mais_antiga = min(m["ocorridaEm"] for m, _ in plano["cands"])
    # no mundo real as Falas próprias posteriores à Candidata ainda não existiriam: não vão ao modelo
    janela = [m for m in plano["janela"] if not (e_propria(cfg, m) and m["ocorridaEm"] > mais_antiga)]
    visto = {**plano, "janela": janela}
    pedido = montar_pedido(cfg, visto, bordas.nomes(), *bordas.regras())
    try:
        try:
            decisao = bordas.consultar(pedido, esquema_da_decisao(cfg))
        finally:
            try:
                bordas.arquivar()
            except ErroAtento:
                pass  # não esconde o erro da consulta
        return classificar_decisao(cfg, visto, decisao), None
    except ErroAtento as e:
        return None, str(e)
    except Exception as e:  # o que o Atento não previu: só se diz o tipo
        return None, type(e).__name__


def repetir(cfg, mensagens, ini_ms, fim_ms, bordas=None, passo_ms=60000, com_modelo=True, fuso_horas=None):
    """Repete o dia [ini_ms, fim_ms) com a configuração do Grupo. `mensagens` traz o dia e o que veio antes dele (a
    Janela do primeiro passo), em qualquer ordem. Os passos seguem até o Debounce depois do fim do dia: a mensagem
    dos últimos segundos também amadurece e é avaliada, como o Tick faria. Devolve o relato; não muda as mensagens
    recebidas. `fuso_horas` é o das horas por Resposta (padrão: o da configuração)."""
    todas = sorted(mensagens, key=lambda m: m["ocorridaEm"])
    instantes = [m["ocorridaEm"] for m in todas]
    posicao = {m["id"]: i for i, m in enumerate(todas)}
    dia = [m for m in todas if ini_ms <= m["ocorridaEm"] < fim_ms]
    estado = {"vistas": {m["id"] for m in todas if m["ocorridaEm"] < ini_ms}, "tentativas": {}}
    relato = {**_cobertura(dia, ini_ms, fim_ms), "candidatas": [], "descartadas": [], "perdidas_pelo_gatilho": [],
              "chamadas_ao_modelo": 0, "consultas_previstas": 0, "falhas": 0, "parada": False}
    fuso = datetime.timezone(datetime.timedelta(hours=cfg["fuso_horas"] if fuso_horas is None else fuso_horas))
    por_hora = {}
    for agora in range(ini_ms, fim_ms + cfg["debounce_s"] * 1000 + passo_ms, passo_ms):
        lo = bisect.bisect_left(instantes, agora - cfg["janela_min"] * 60000)
        hi = bisect.bisect_right(instantes, agora)
        msgs = todas[lo:hi]
        estado["a_avaliar"] = [m["id"] for m in msgs if m["ocorridaEm"] < fim_ms and m["id"] not in estado["vistas"]]
        if not estado["a_avaliar"]:
            continue
        plano = planejar(cfg, msgs, estado, agora)
        local = {m["id"]: i for i, m in enumerate(msgs)}
        for d in plano["descartadas"]:
            m = msgs[local[d["id"]]]
            relato["descartadas"].append({
                "id": d["id"], "hora_ms": m["ocorridaEm"], "consultada_em_ms": agora, "motivo": d["motivo"],
                "tipo": tipo_de_provocacao(cfg, msgs, local[d["id"]]), "mensagem": _truncar(m.get("conteudo")),
                "fala_de_entao": _fala_de_entao(cfg, todas, posicao[d["id"]])})
        if plano["cands"]:
            relato["consultas_previstas"] += 1
            classe, sem = None, "sem consulta"
            if com_modelo:
                parou = relato["parada"]
                classe, sem = _modelo(cfg, plano, bordas, agora, parou)
                if sem == MOTIVO_PARADA:
                    relato["parada"] = True
                elif sem is not None:
                    relato["falhas"] += 1
                    relato["chamadas_ao_modelo"] += 1
                else:
                    relato["chamadas_ao_modelo"] += 1
            recusa = {}
            if classe:
                for ref, motivo in classe["recusadas"]:
                    if ref in classe["refs"]:
                        recusa[classe["refs"][ref]["id"]] = motivo
            texto = {m["id"]: t for m, t in classe["ok"]} if classe else {}
            for m, tipo in plano["cands"]:
                c = {"id": m["id"], "hora_ms": m["ocorridaEm"], "consultada_em_ms": agora, "tipo": tipo,
                     "mensagem": _truncar(m.get("conteudo")),
                     "fala_de_entao": _fala_de_entao(cfg, todas, posicao[m["id"]])}
                if not com_modelo:
                    c.update(decisao="sem consulta")
                elif classe is None:
                    c.update(decisao="sem decisao", motivo=sem)
                elif m["id"] in texto:
                    c.update(decisao="responde", texto=_truncar(texto[m["id"]]))
                    hora = datetime.datetime.fromtimestamp(agora / 1000, fuso).strftime("%Y-%m-%d %H")
                    por_hora[hora] = por_hora.get(hora, 0) + 1
                elif m["id"] in classe["silenciadas"]:
                    c.update(decisao="silencio", motivo=classe["silenciadas"][m["id"]])
                elif m["id"] in recusa:
                    c.update(decisao="recusada", motivo=recusa[m["id"]])
                else:
                    c.update(decisao="omitida")
                relato["candidatas"].append(c)
        estado["vistas"].update(m["id"] for m in plano["novas"])
    achadas = {c["id"] for c in relato["candidatas"]} | {d["id"] for d in relato["descartadas"]}
    for m in dia:
        i = posicao[m["id"]]
        if not e_propria(cfg, m) and m["id"] not in achadas and _fala_de_entao(cfg, todas, i):
            relato["perdidas_pelo_gatilho"].append(
                {"id": m["id"], "hora_ms": m["ocorridaEm"], "mensagem": _truncar(m.get("conteudo"))})
    relato["respostas_por_hora"] = [
        {"hora": h, "respostas": n, "acima_do_limite": n > cfg["max_respostas_hora"]}
        for h, n in sorted(por_hora.items())]
    relato["totais"] = _totais(relato)
    return relato


def _totais(relato):
    cs = relato["candidatas"]
    descartes = {}
    for d in relato["descartadas"]:
        descartes[d["motivo"]] = descartes.get(d["motivo"], 0) + 1
    conta = lambda x: sum(1 for c in cs if c["decisao"] == x)
    return {"candidatas": len(cs), "responde": conta("responde"), "silencio": conta("silencio"),
            "recusada": conta("recusada"), "omitida": conta("omitida"), "sem_decisao": conta("sem decisao"), "sem_consulta": conta("sem consulta"),
            "descartes": descartes, "perdidas_pelo_gatilho": len(relato["perdidas_pelo_gatilho"]),
            "chamadas_ao_modelo": relato["chamadas_ao_modelo"]}
