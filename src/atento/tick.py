"""O Tick: um Grupo. Fala com o mundo só por Bordas; a decisão do que fazer é do núcleo."""
from dataclasses import dataclass
from typing import Callable

from .erros import ErroAtento, ErroMarcadorExpirado
from .classificacao import tipo_de_provocacao
from .plano import esquema_da_decisao, montar_pedido, planejar, sem_cpf, validar

VISTAS_MAX = 2000
MAX_PAGINAS = 20


@dataclass
class Bordas:
    verificar: Callable          # () -> None; levanta se a conversa lida não é o Grupo configurado
    ponto_de_partida: Callable   # () -> marcador do Diário de agora
    diario: Callable             # (marcador) -> {"chegadas": [...], "proximo": str, "ultima": bool}
    janela: Callable             # (desde_ms) -> [mensagem] cronológica; "conteudo" é o texto vigente
    nomes: Callable              # () -> {autorId: nome}
    consultar: Callable          # (pedido, esquema) -> Decisão (dict)
    arquivar: Callable           # () -> None
    gravar: Callable             # (estado) -> None
    regras: Callable             # () -> (regras, contexto)
    registrar: Callable          # (evento: dict) -> None; Trilha de Decisões
    enviar: Callable             # (identificador, texto) -> None; levanta ErroAtento (ErroEnvioPermanente se não se cura)
    confirmar: Callable          # (identificador) -> estado do Envio no malote (str)
    parado: Callable             # () -> bool; há arquivo de Parada de Emergência, global ou do Grupo


def ler_diario(bordas, marcador):
    """Lê o Diário até o fim. Devolve (ids novos, ids editados, marcador seguinte)."""
    novos, editados = [], []
    for _ in range(MAX_PAGINAS):
        pagina = bordas.diario(marcador)
        for c in pagina["chegadas"]:
            if not c.get("mensagemId"):
                continue  # o malote declara mensagemId nulo em alguns tipos; sem id não há o que avaliar
            if c.get("tipo") == "mensagem":
                novos.append(c["mensagemId"])
            elif c.get("tipo") == "edicao":
                editados.append(c["mensagemId"])
        marcador = pagina["proximo"]
        if pagina["ultima"]:
            return novos, editados, marcador
    raise ErroAtento(f"a leitura do Diário não chegou ao fim em {MAX_PAGINAS} páginas")


def _marcador_de_partida(cfg, estado, bordas, agora_ms, relato):
    """(marcador de onde ler, se é um reinício). Sem Cursor, ou com Cursor gravado há mais que a idade
    máxima, parte do ponto de partida do Diário sem ler o acúmulo. Quem reinicia semeia os ids a avaliar
    com a janela (ver `tick`): o que chegou no intervalo e ainda é mais novo que a idade máxima não se perde."""
    cursor = estado.get("cursor")
    if cursor and agora_ms - cursor["em_ms"] <= cfg["max_idade_min"] * 60000:
        return cursor["marcador"], False
    if cursor:
        bordas.registrar({"evento": "cursor_reiniciado", "motivo": "parado há mais que a idade máxima"})
        relato["reiniciou"] = True
    return bordas.ponto_de_partida(), True


def _parar(estado, bordas, agora_ms, relato, no_inicio):
    """Parada de Emergência vista pelo Tick. Não lê o Diário, não consulta o modelo, não pede Envio e não mexe
    no Cursor; só deixa a marca que o primeiro Tick sem parada usa para recomeçar do presente."""
    estado["parado_em"] = agora_ms
    relato["parado"] = True
    if no_inicio:
        try:
            bordas.arquivar()  # recolher agente do modelo que sobrou não fala com o malote nem com o modelo
        except ErroAtento:
            pass
    bordas.gravar(estado)
    return relato


def _descartar_na_retomada(estado, bordas, ids, relato):
    """Primeiro Tick sem parada, depois de uma: o que chegou antes dele não se responde."""
    for i in ids:
        bordas.registrar({"evento": "descartada", "id": i, "motivo": "retomada da parada"})
    estado["vistas"] = (estado.get("vistas", []) + list(ids))[-VISTAS_MAX:]
    estado["tentativas"] = {i: v for i, v in estado.get("tentativas", {}).items() if i not in set(ids)}
    relato["retomada"] = len(ids)


def tick(cfg, estado, bordas, agora_ms):
    """Um Tick. Devolve o relato. Falha de leitura ou do modelo levanta ErroAtento depois de
    gravar no estado o que já aconteceu. O estado não guarda texto de mensagem do Grupo; guarda o da Resposta decidida até o pedido ser aceito."""
    relato = {"novas": 0, "candidatas": 0, "descartadas": [], "respostas": 0, "recusadas": 0,
              "silencios": 0, "omitidas": 0, "expiradas": 0, "semeadas": 0, "reiniciou": False,
              "parado": False, "retomada": 0}
    if bordas.parado():
        return _parar(estado, bordas, agora_ms, relato, no_inicio=True)
    retomando = estado.pop("parado_em", None) is not None  # sai do estado junto com os descartes, na mesma gravação
    bordas.verificar()
    bordas.arquivar()  # recolhe agente de Tick anterior morto no meio
    marcador, semear = _marcador_de_partida(cfg, estado, bordas, agora_ms, relato)
    try:
        novos, editados, proximo = ler_diario(bordas, marcador)
    except ErroMarcadorExpirado:
        bordas.registrar({"evento": "cursor_reiniciado", "motivo": "marcador expirado"})
        relato["reiniciou"] = True
        semear = True
        novos, editados, proximo = [], [], bordas.ponto_de_partida()
    if editados:  # texto vigente mudou: a mensagem volta a ser avaliada
        fora = set(editados)
        estado["vistas"] = [i for i in estado.get("vistas", []) if i not in fora]
        estado["tentativas"] = {i: v for i, v in estado.get("tentativas", {}).items() if i not in fora}
    a_avaliar = list(dict.fromkeys(estado.get("a_avaliar", []) + novos + editados))
    msgs = None
    if semear:  # a janela é lida ANTES de gravar o Cursor: se ela falhar, o próximo Tick semeia de novo
        msgs = bordas.janela(agora_ms - cfg["janela_min"] * 60000)
        limite = agora_ms - cfg["max_idade_min"] * 60000
        conhecidas = set(a_avaliar) | set(estado.get("vistas", []))
        semeadas = [m["id"] for m in msgs if m["ocorridaEm"] >= limite and m["id"] not in conhecidas]
        a_avaliar += semeadas
        relato["semeadas"] = len(semeadas)
    if retomando:  # vale depois de semear: o reinício do Cursor não traz de volta o que chegou durante a parada
        _descartar_na_retomada(estado, bordas, a_avaliar, relato)
        a_avaliar = []
    estado["a_avaliar"] = a_avaliar
    estado["cursor"] = {"marcador": proximo, "em_ms": agora_ms}  # em toda leitura bem-sucedida, até a vazia
    bordas.gravar(estado)  # os ids estão guardados: o marcador pode andar
    if not a_avaliar:
        estado["ultimo_tick_ok_ms"] = agora_ms
        bordas.gravar(estado)
        return relato
    if msgs is None:
        msgs = bordas.janela(agora_ms - cfg["janela_min"] * 60000)
    lidas = {m["id"] for m in msgs}
    for i in a_avaliar:
        if i not in lidas:  # saiu da janela, ou o malote já não tem a mensagem
            bordas.registrar({"evento": "expirada", "id": i})
            relato["expiradas"] += 1
    estado["a_avaliar"] = [i for i in a_avaliar if i in lidas]
    estado["tentativas"] = {i: v for i, v in estado.get("tentativas", {}).items() if i in lidas}
    plano = planejar(cfg, msgs, estado, agora_ms)
    relato.update(novas=len(plano["novas"]), candidatas=len(plano["cands"]),
                  descartadas=list(plano["descartadas"]))
    posicao = {m["id"]: i for i, m in enumerate(msgs)}
    for d in plano["descartadas"]:
        bordas.registrar({"evento": "descartada", **d,
                          "tipo": tipo_de_provocacao(cfg, msgs, posicao[d["id"]])})
    if plano["cands"]:
        if bordas.parado():  # a Parada pode ter chegado depois do início do Tick
            return _parar(estado, bordas, agora_ms, relato, no_inicio=False)
        regras, contexto = bordas.regras()  # antes de gastar tentativa: regras ilegíveis não esgotam a Candidata
        tentativas = estado.setdefault("tentativas", {})
        for m, _ in plano["cands"]:
            tentativas[m["id"]] = tentativas.get(m["id"], 0) + 1
        tipo_de = {m["id"]: t for m, t in plano["cands"]}
        pergunta_de = {m["id"]: sem_cpf(m.get("conteudo"))[:200] for m, _ in plano["cands"]}
        bordas.gravar(estado)
        pedido = montar_pedido(cfg, plano, bordas.nomes(), regras, contexto)
        try:
            decisao = bordas.consultar(pedido, esquema_da_decisao(cfg))
        finally:
            try:
                bordas.arquivar()
            except ErroAtento:
                pass  # não esconde o erro da consulta
        ok, recusadas = validar(cfg, plano, decisao)
        refs = {i + 1: m for i, m in enumerate(plano["janela"])}
        silenciadas = {refs[x["ref"]]["id"]: sem_cpf(x.get("motivo")) for x in decisao["silencio"]
                       if x.get("ref") in refs and refs[x["ref"]]["id"] in tipo_de}
        recusadas_ids = {refs[r]["id"] for r, _ in recusadas if r in refs}
        decididos = {m["id"] for m, _ in ok}
        for m, texto in ok:
            bordas.registrar({"evento": "resposta", "id": m["id"], "tipo": tipo_de[m["id"]],
                              "pergunta": pergunta_de[m["id"]], "texto": texto})
        for m, _ in plano["cands"]:
            if m["id"] in silenciadas:
                bordas.registrar({"evento": "silencio", "id": m["id"], "tipo": tipo_de[m["id"]],
                                  "pergunta": pergunta_de[m["id"]], "motivo": silenciadas[m["id"]]})
            elif m["id"] not in decididos and m["id"] not in recusadas_ids:
                relato["omitidas"] += 1
                bordas.registrar({"evento": "omitida", "id": m["id"], "tipo": tipo_de[m["id"]],
                                  "pergunta": pergunta_de[m["id"]]})
        for ref, motivo in recusadas:
            id_ = refs[ref]["id"] if ref in refs else None
            bordas.registrar({"evento": "recusada", "id": id_, "tipo": tipo_de.get(id_), "motivo": motivo})
        relato.update(respostas=len(ok), recusadas=len(recusadas), silencios=len(silenciadas))
    resolvidas = [m["id"] for m in plano["novas"]]
    estado["vistas"] = (estado.get("vistas", []) + resolvidas)[-VISTAS_MAX:]
    estado["a_avaliar"] = [i for i in estado["a_avaliar"] if i not in set(resolvidas)]
    estado["ultimo_tick_ok_ms"] = agora_ms
    bordas.gravar(estado)
    return relato
