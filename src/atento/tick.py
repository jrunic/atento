"""O Tick: um Grupo. Fala com o mundo só por Bordas; a decisão do que fazer é do núcleo."""
import contextlib
from dataclasses import dataclass, field
from typing import Callable, Optional

from .envio import decidir_envio, identificador_de_envio, podar, vagas
from .erros import ErroAtento, ErroEnvioPermanente, ErroMarcadorExpirado
from .classificacao import e_propria, mencoes_desconhecidas, tipo_de_provocacao
from .plano import CONSULTAS_MAX, classificar_decisao, esquema_da_decisao, mascarar, montar_pedido, planejar

VISTAS_MAX = 2000
PENDENTE_MAX_MIN = 10
MAX_PAGINAS = 20


def _sem_conferencia():
    """Conferência de workspace que não confere nada (o padrão das Bordas de quem não a injeta)."""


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
    conferir: Callable = field(default=_sem_conferencia)  # () -> None; levanta se o workspace não é a pasta do Grupo
    anexos: Optional[Callable] = None      # (plano, mensagens) -> preparo dos anexos (ver `conversao.preparar`); None = sem
    limpar_anexos: Callable = field(default=lambda: None)  # () -> None; apaga o que o preparo deixou e a marca
    total: Optional[object] = None  # o Limite Total (LimiteTotal): vagas, cheio, registrar, trava; None = sem limite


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


def _descartar_decidida(estado, bordas, id_, motivo, agora_ms):
    """A Resposta decidida sai do estado (e o texto com ela) e a mensagem fica marcada como respondida."""
    estado.get("decididas", {}).pop(id_, None)
    estado.setdefault("respondidas", {})[id_] = {"destino": "descartada", "em_ms": agora_ms}
    bordas.registrar({"evento": "descartada", "id": id_, "motivo": motivo})


def _parar(cfg, estado, bordas, agora_ms, relato, no_inicio):
    """Parada de Emergência vista pelo Tick. Não lê o Diário, não consulta o modelo, não pede Envio e não mexe
    no Cursor; só deixa a marca que o primeiro Tick sem parada usa para recomeçar do presente."""
    estado["parado_em"] = agora_ms
    relato["parado"] = True
    for id_, d in list(estado.get("decididas", {}).items()):  # o texto não fica parado dias no estado
        if agora_ms - d["em"] > cfg["max_idade_min"] * 60000:
            _descartar_decidida(estado, bordas, id_, "idade", agora_ms)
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


def _preparar_anexos(cfg, plano, msgs, bordas):
    """O preparo dos anexos da consulta, ou None se o Grupo não os liga. Falha do preparo não derruba o Tick: a
    consulta segue sem arquivos, e o pedido diz que eles não puderam ser entregues. A mensagem de cada arquivo entra
    na janela do pedido (as referências do pedido e da Decisão são as da janela)."""
    if not cfg.get("anexos") or bordas.anexos is None:
        return None
    try:
        preparo = bordas.anexos(plano, msgs)
    except Exception as e:  # só o tipo do erro: nunca a mensagem, que pode trazer caminho ou conteúdo
        bordas.registrar({"evento": "anexos_falhou", "motivo": type(e).__name__})
        bordas.limpar_anexos()
        return {"imagens": [], "textos": [], "omitidos": [], "sem_anexos": True}
    for o in preparo["omitidos"]:  # só o motivo e os ids: nunca conteúdo do arquivo nem nome que o remetente deu
        bordas.registrar({"evento": "anexo_omitido", "id": o.get("id"), "motivo": o["motivo"], "para": o.get("para", [])})
    ids = {e["mensagemId"] for lista in (preparo["imagens"], preparo["textos"], preparo["omitidos"])
           for e in lista if e.get("mensagemId")}
    na_janela = {m["id"] for m in plano["janela"]}
    extras = [m for m in msgs if m["id"] in ids and m["id"] not in na_janela]
    if extras:
        plano["janela"] = sorted(plano["janela"] + extras, key=lambda m: m["ocorridaEm"])
    return preparo


def _consultar(cfg, estado, plano, nomes, regras, contexto, preparo, bordas):
    """Uma consulta ao modelo. Com arquivos, a falha da consulta (recusa de imagem pelo cliente, pedido grande demais
    para o argumento, tempo) tem uma segunda tentativa, sem arquivos e com o aviso no pedido: um arquivo não pode custar
    a pergunta. A segunda conta no teto de consultas. O agente da primeira é arquivado antes de a marca sair: um agente
    que sobrou (o `--wait-timeout` não o encerra) ainda não pode abrir página."""
    esquema = esquema_da_decisao(cfg)
    imagens = [i["caminho"] for i in (preparo or {}).get("imagens", [])]
    com_arquivo = bool(imagens or (preparo or {}).get("textos"))
    pedido = montar_pedido(cfg, plano, nomes, regras, contexto, preparo)
    try:
        return bordas.consultar(pedido, esquema, imagens=imagens) if imagens else bordas.consultar(pedido, esquema)
    except ErroAtento as e:
        if not com_arquivo:
            raise
        bordas.registrar({"evento": "consulta_repetida_sem_arquivos", "motivo": str(e)[:80]})
        recolhido = True
        try:
            recolhido = bordas.arquivar() is not False
        except ErroAtento:
            recolhido = False
        bordas.limpar_anexos(manter_marca=not recolhido)
        for m, _ in plano["cands"]:
            estado["consultas"][m["id"]] = estado["consultas"].get(m["id"], 0) + 1
        bordas.gravar(estado)
        return bordas.consultar(montar_pedido(cfg, plano, nomes, regras, contexto, {"sem_anexos": True}), esquema)


def _editadas_a_reavaliar(cfg, estado, bordas, editados, relato):
    """Das mensagens editadas, as que voltam à avaliação. Edição de mensagem cuja Resposta já tem pedido de Envio
    (ou foi descartada) é ignorada: a segunda Resposta dobraria a primeira, e o malote recusa o mesmo identificador
    com texto diferente. Edição de mensagem cuja Resposta decidida ainda não saiu troca a Resposta pela do texto novo."""
    reavaliar = []
    for i in editados:
        r = estado.get("respondidas", {}).get(i)
        if r and r["destino"] == "decidida" and i in estado.get("decididas", {}):
            if estado.get("consultas", {}).get(i, 0) >= cfg.get("max_consultas_por_mensagem", CONSULTAS_MAX):
                # a edição além do teto não apaga a Resposta que já saiu da consulta: ela segue para o Envio
                bordas.registrar({"evento": "edicao_ignorada", "id": i, "motivo": "teto de consultas"})
                relato["edicoes_ignoradas"] += 1
                continue
            del estado["decididas"][i]
            del estado["respondidas"][i]
            bordas.registrar({"evento": "resposta_trocada", "id": i})
            reavaliar.append(i)
        elif r:
            bordas.registrar({"evento": "edicao_ignorada", "id": i})
            relato["edicoes_ignoradas"] += 1
        else:
            reavaliar.append(i)
    return reavaliar


def _situacao_do_envio(bordas, identificador):
    """Estado do Envio no malote. Falha ao perguntar, ou resposta sem o campo, conta como pendente."""
    try:
        return str(bordas.confirmar(identificador))
    except ErroAtento:
        return "desconhecido"


def _conferir_pendentes(estado, bordas, agora_ms, relato, falhas):
    """Reconsulta os Envios pedidos e ainda não confirmados. Falhou, ou pendente além do prazo, é erro do Tick uma vez."""
    pendentes = estado.get("a_confirmar", {})
    for ident, desde in list(pendentes.items()):
        situacao = _situacao_do_envio(bordas, ident)
        if situacao == "enviado":
            del pendentes[ident]
            bordas.registrar({"evento": "envio", "identificador": ident, "estado": situacao})
        elif situacao == "falhou":
            del pendentes[ident]
            bordas.registrar({"evento": "envio", "identificador": ident, "estado": situacao})
            falhas.append(f"Envio {ident} falhou no malote")
        elif agora_ms - desde > PENDENTE_MAX_MIN * 60000:
            del pendentes[ident]
            bordas.registrar({"evento": "envio", "identificador": ident, "estado": "pendente além do prazo"})
            falhas.append(f"Envio {ident} segue pendente há mais de {PENDENTE_MAX_MIN} min e pode ainda sair")
        else:
            relato["pendentes"] += 1


def _enviar_decididas(cfg, estado, bordas, agora_ms, relato, falhas, ids):
    """Pede o Envio das Respostas decididas em `ids`, uma a uma, na ordem das guardas (idade, já pedida, Parada, Limite do Grupo, Limite Total).
    Devolve True se a Parada interrompeu. Falha do pedido fica em `falhas` e a Resposta continua guardada."""
    decididas = estado.get("decididas", {})
    for id_ in ids:
        if id_ not in decididas:
            continue
        d = decididas[id_]
        if agora_ms - d["em"] > cfg["max_idade_min"] * 60000:
            _descartar_decidida(estado, bordas, id_, "idade", agora_ms)
            continue
        with contextlib.ExitStack() as pilha:
            if bordas.total is not None:  # verificar o teto, pedir o Envio e registrar acontecem sob a trava
                try:
                    pilha.enter_context(bordas.total.trava())
                except ErroAtento as e:  # prazo do Grupo esgotado na trava: adia, a Resposta continua guardada
                    falhas.append(str(e))
                    break
            total_cheio = bordas.total is not None and bordas.total.cheio(agora_ms)
            veredito = decidir_envio(cfg, estado, id_, agora_ms, bordas.parado(), total_cheio)
            ident = identificador_de_envio(cfg, id_)
            if veredito == "pular":
                decididas.pop(id_)
                continue
            if veredito == "parar":
                _parar(cfg, estado, bordas, agora_ms, relato, no_inicio=False)
                return True
            if veredito == "limite":
                _descartar_decidida(estado, bordas, id_, "limite do Grupo", agora_ms)
                relato["limite"] += 1
                continue
            if veredito == "limite_total":
                _descartar_decidida(estado, bordas, id_, "limite total", agora_ms)
                relato["limite_total"] += 1
                continue
            try:
                bordas.enviar(ident, d["texto"])
            except ErroEnvioPermanente as e:
                _descartar_decidida(estado, bordas, id_, "falha permanente do Envio", agora_ms)
                falhas.append(str(e))
                continue
            except ErroAtento as e:
                falhas.append(str(e))
                continue
            if bordas.total is not None:
                bordas.total.registrar(agora_ms)  # o pedido foi aceito: só ele gasta vaga do total
        decididas.pop(id_)  # pedido aceito: o texto sai do estado
        estado.setdefault("enviados", {})[ident] = agora_ms
        estado.setdefault("envios_hora", []).append(agora_ms)
        estado.setdefault("a_confirmar", {})[ident] = agora_ms
        estado.setdefault("respondidas", {})[id_] = {"destino": "pedido", "em_ms": agora_ms}
        bordas.gravar(estado)
        relato["enviadas"] += 1
        situacao = _situacao_do_envio(bordas, ident)
        bordas.registrar({"evento": "envio", "id": id_, "identificador": ident, "estado": situacao})
        if situacao == "enviado":
            del estado["a_confirmar"][ident]
        elif situacao == "falhou":
            del estado["a_confirmar"][ident]
            falhas.append(f"Envio {ident} falhou no malote")
        else:
            relato["pendentes"] += 1
    return False


def _fechar_parado(estado, bordas, relato, falhas):
    """A Parada interrompeu no meio dos Envios: o erro de um Envio anterior ainda se reporta."""
    if falhas:
        raise ErroAtento("; ".join(falhas))
    return relato


def _terminar(estado, bordas, agora_ms, relato, falhas):
    """Fim do Tick: grava, e só marca o Tick como bem-sucedido se nenhum Envio falhou."""
    relato["falharam"] = len(falhas)
    if not falhas:
        estado["ultimo_tick_ok_ms"] = agora_ms
    bordas.gravar(estado)
    if falhas:
        raise ErroAtento("; ".join(falhas))
    return relato


def tick(cfg, estado, bordas, agora_ms):
    """Um Tick. Devolve o relato. Falha de leitura ou do modelo levanta ErroAtento depois de
    gravar no estado o que já aconteceu. O estado não guarda texto de mensagem do Grupo; guarda o da Resposta decidida até o pedido ser aceito."""
    relato = {"novas": 0, "candidatas": 0, "descartadas": [], "respostas": 0, "recusadas": 0,
              "silencios": 0, "omitidas": 0, "expiradas": 0, "semeadas": 0, "reiniciou": False,
              "parado": False, "retomada": 0,
              "enviadas": 0, "pendentes": 0, "falharam": 0, "limite": 0, "limite_total": 0,
              "edicoes_ignoradas": 0, "mencoes_desconhecidas": 0}
    falhas = []
    if bordas.parado():
        return _parar(cfg, estado, bordas, agora_ms, relato, no_inicio=True)
    retomando = estado.pop("parado_em", None) is not None  # sai do estado junto com os descartes, na mesma gravação
    if retomando:  # o que foi decidido antes da parada não sai depois dela
        for id_ in list(estado.get("decididas", {})):
            _descartar_decidida(estado, bordas, id_, "retomada da parada", agora_ms)
    bordas.conferir()  # o workspace do Paseo é a pasta do Grupo: o defeito aparece no primeiro Tick
    bordas.verificar()
    recolhido = bordas.arquivar()  # recolhe agente de Tick anterior morto no meio
    bordas.limpar_anexos(manter_marca=recolhido is False)  # a marca só sai se o agente de uma consulta morta saiu
    if not cfg["enviar"]:  # o texto da Persona não fica guardado num Grupo que não envia
        for id_ in list(estado.get("decididas", {})):
            _descartar_decidida(estado, bordas, id_, "envio desligado", agora_ms)
    podar(estado, agora_ms)
    _conferir_pendentes(estado, bordas, agora_ms, relato, falhas)
    decididas_agora = []  # as deste Tick: a Resposta trocada por edição tem o mesmo id da antiga
    if _enviar_decididas(cfg, estado, bordas, agora_ms, relato, falhas, list(estado.get("decididas", {}))):
        return _fechar_parado(estado, bordas, relato, falhas)
    marcador, semear = _marcador_de_partida(cfg, estado, bordas, agora_ms, relato)
    try:
        novos, editados, proximo = ler_diario(bordas, marcador)
    except ErroMarcadorExpirado:
        bordas.registrar({"evento": "cursor_reiniciado", "motivo": "marcador expirado"})
        relato["reiniciou"] = True
        semear = True
        novos, editados, proximo = [], [], bordas.ponto_de_partida()
    editados = _editadas_a_reavaliar(cfg, estado, bordas, editados, relato)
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
        return _terminar(estado, bordas, agora_ms, relato, falhas)
    if msgs is None:
        msgs = bordas.janela(agora_ms - cfg["janela_min"] * 60000)
    lidas = {m["id"] for m in msgs}
    for i in a_avaliar:
        if i not in lidas:  # saiu da janela, ou o malote já não tem a mensagem
            bordas.registrar({"evento": "expirada", "id": i})
            relato["expiradas"] += 1
    estado["a_avaliar"] = [i for i in a_avaliar if i in lidas]
    estado["tentativas"] = {i: v for i, v in estado.get("tentativas", {}).items() if i in lidas}
    estado["consultas"] = {i: v for i, v in estado.get("consultas", {}).items() if i in lidas}
    plano = planejar(cfg, msgs, estado, agora_ms)
    if cfg["enviar"]:  # os Limites cortam antes da consulta: Candidata sem vaga no Grupo ou no total não vai ao modelo
        cands = plano["cands"]
        corte_grupo = max(0, len(cands) - vagas(cfg, estado, agora_ms))
        restantes = len(cands) - corte_grupo
        corte_total = max(0, restantes - bordas.total.vagas(agora_ms)) if bordas.total is not None else 0
        for m, _ in cands[:corte_grupo]:
            plano["descartadas"].append({"id": m["id"], "motivo": "limite do Grupo"})
        for m, _ in cands[corte_grupo:corte_grupo + corte_total]:
            plano["descartadas"].append({"id": m["id"], "motivo": "limite total"})
        relato["limite"] += corte_grupo
        relato["limite_total"] += corte_total
        plano["cands"] = cands[corte_grupo + corte_total:]
        cortadas = {m["id"] for m, _ in cands[:corte_grupo + corte_total]}
        if cortadas:  # a Candidata cortada é resolvida já: uma consulta que falhe depois não a corta de novo
            estado["vistas"] = (estado.get("vistas", []) + sorted(cortadas))[-VISTAS_MAX:]
            estado["a_avaliar"] = [i for i in estado["a_avaliar"] if i not in cortadas]
            bordas.gravar(estado)
    relato.update(novas=len(plano["novas"]), candidatas=len(plano["cands"]),
                  descartadas=list(plano["descartadas"]))
    posicao = {m["id"]: i for i, m in enumerate(msgs)}
    for d in plano["descartadas"]:
        bordas.registrar({"evento": "descartada", **d,
                          "tipo": tipo_de_provocacao(cfg, msgs, posicao[d["id"]])})
    for m in plano["novas"]:  # persona_tokens errado deixa a Persona muda: a menção desconhecida denuncia
        numeros = [] if e_propria(cfg, m) else mencoes_desconhecidas(cfg, m.get("conteudo"))
        if numeros:
            bordas.registrar({"evento": "mencao_desconhecida", "id": m["id"], "numeros": numeros})
            relato["mencoes_desconhecidas"] += 1
    if plano["cands"]:
        if bordas.parado():  # a Parada pode ter chegado depois do início do Tick
            return _parar(cfg, estado, bordas, agora_ms, relato, no_inicio=False)
        regras, contexto = bordas.regras()  # antes de gastar tentativa: regras ilegíveis não esgotam a Candidata
        nomes = bordas.nomes()  # idem: falha ao ler os participantes não gasta tentativa nem consulta
        tipo_de = {m["id"]: t for m, t in plano["cands"]}
        pergunta_de = {m["id"]: mascarar(cfg, m.get("conteudo"))[:200] for m, _ in plano["cands"]}
        consultou, recolhido = False, True
        try:  # do preparo ao fim da consulta: o que ficou no disco sai por qualquer caminho
            preparo = _preparar_anexos(cfg, plano, msgs, bordas)
            if preparo is not None and bordas.parado():  # a Parada pode ter chegado durante o preparo
                return _parar(cfg, estado, bordas, agora_ms, relato, no_inicio=False)
            tentativas, consultas = estado.setdefault("tentativas", {}), estado.setdefault("consultas", {})
            for m, _ in plano["cands"]:
                tentativas[m["id"]] = tentativas.get(m["id"], 0) + 1
                consultas[m["id"]] = consultas.get(m["id"], 0) + 1
            bordas.gravar(estado)
            consultou = True
            decisao = _consultar(cfg, estado, plano, nomes, regras, contexto, preparo, bordas)
        finally:
            try:
                if consultou:
                    recolhido = bordas.arquivar() is not False
            except ErroAtento:
                recolhido = False  # não esconde o erro da consulta
            finally:
                bordas.limpar_anexos(manter_marca=not recolhido)
        c = classificar_decisao(cfg, plano, decisao)
        ok, recusadas, silenciadas, refs = c["ok"], c["recusadas"], c["silenciadas"], c["refs"]
        omitidas = set(c["omitidas"])
        encaminham = {refs[r["ref"]]["id"] for r in decisao["respostas"]
                      if cfg.get("marcar_encaminhamento") and r.get("encaminhar") is True and r.get("ref") in refs}
        for m, texto in ok:
            if cfg["enviar"]:  # o texto fica guardado só até o pedido de Envio ser aceito
                estado.setdefault("decididas", {})[m["id"]] = {"texto": texto, "em": m["ocorridaEm"]}
                decididas_agora.append(m["id"])
                estado.setdefault("respondidas", {})[m["id"]] = {"destino": "decidida", "em_ms": agora_ms}
            bordas.registrar({"evento": "resposta", "id": m["id"], "tipo": tipo_de[m["id"]],
                              "pergunta": pergunta_de[m["id"]], "texto": texto,
                              **({"encaminhar": True} if m["id"] in encaminham else {})})
        for m, _ in plano["cands"]:
            if m["id"] in silenciadas:
                bordas.registrar({"evento": "silencio", "id": m["id"], "tipo": tipo_de[m["id"]],
                                  "pergunta": pergunta_de[m["id"]], "motivo": silenciadas[m["id"]]})
            elif m["id"] in omitidas:
                relato["omitidas"] += 1
                bordas.registrar({"evento": "omitida", "id": m["id"], "tipo": tipo_de[m["id"]],
                                  "pergunta": pergunta_de[m["id"]]})
        for ref, motivo in recusadas:
            id_ = refs[ref]["id"] if ref in refs else None
            bordas.registrar({"evento": "recusada", "id": id_, "tipo": tipo_de.get(id_), "motivo": motivo})
        relato.update(respostas=len(ok), recusadas=len(recusadas), silencios=len(silenciadas))
    resolvidas = [m["id"] for m in plano["novas"]]
    estado["vistas"] = list(dict.fromkeys(estado.get("vistas", []) + resolvidas))[-VISTAS_MAX:]  # sem repetir as cortadas
    estado["a_avaliar"] = [i for i in estado["a_avaliar"] if i not in set(resolvidas)]
    bordas.gravar(estado)
    if _enviar_decididas(cfg, estado, bordas, agora_ms, relato, falhas, decididas_agora):
        return _fechar_parado(estado, bordas, relato, falhas)
    return _terminar(estado, bordas, agora_ms, relato, falhas)
