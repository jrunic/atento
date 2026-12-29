"""Plano do Lote, validação da Decisão e pedido ao modelo. Funções puras, sem I/O."""
import datetime
import re

from .classificacao import e_propria, tipo_de_provocacao
from .erros import ErroAtento

CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
TENTATIVAS_MAX = 2
CONSULTAS_MAX = 3  # o teto por mensagem, quando a configuração não o traz (testes com configuração parcial)


def sem_cpf(texto):
    return CPF.sub("[cpf]", texto or "")


def esquema_da_decisao(cfg):
    n = cfg["max_candidatas_por_lote"]
    bases = ["pasta", "conversa", "ambas"] + (["web"] if cfg.get("pesquisa_web") else [])
    extra = {"encaminhar": {"type": "boolean"}} if cfg.get("marcar_encaminhamento") else {}
    return {
        "type": "object",
        "properties": {
            "respostas": {"type": "array", "maxItems": n, "items": {
                "type": "object",
                "properties": {"ref": {"type": "integer"}, "texto": {"type": "string"},
                               "base": {"type": "string", "enum": bases},
                               "motivo": {"type": "string"}, **extra},
                "required": ["ref", "texto", "base", "motivo", *extra], "additionalProperties": False}},
            "silencio": {"type": "array", "items": {
                "type": "object",
                "properties": {"ref": {"type": "integer"}, "motivo": {"type": "string"}},
                "required": ["ref", "motivo"], "additionalProperties": False}},
        },
        "required": ["respostas", "silencio"], "additionalProperties": False,
    }


def _espera_transcricao(cfg, m, agora_ms):
    """Áudio sem transcrição ainda não é avaliado, até o prazo do Grupo; como no Debounce, fica a avaliar."""
    return bool(m.get("aguardando_transcricao")
                and agora_ms - m["ocorridaEm"] < cfg.get("espera_transcricao_s", 0) * 1000)


def planejar(cfg, msgs, estado, agora_ms):
    """Decide o que este Tick avalia. Não muda o estado.

    `msgs` é a janela de leitura, em ordem cronológica. Se o estado tem `a_avaliar` (os ids que o Diário
    trouxe e ainda não foram resolvidos), só eles entram; sem a chave, vale tudo o que ainda não foi visto.
    Devolve {"novas", "cands", "janela", "descartadas"}.
    """
    maduro = agora_ms - cfg["debounce_s"] * 1000
    vistas = set(estado.get("vistas", []))
    a_avaliar = estado.get("a_avaliar")
    a_avaliar = None if a_avaliar is None else set(a_avaliar)
    novas = [m for m in msgs
             if m["id"] not in vistas and m["ocorridaEm"] <= maduro
             and not _espera_transcricao(cfg, m, agora_ms)
             and (a_avaliar is None or m["id"] in a_avaliar)]
    ids_novas = {m["id"] for m in novas}
    candidatas, descartadas = [], []
    for i, m in enumerate(msgs):
        if m["id"] not in ids_novas or e_propria(cfg, m):
            continue
        tipo = tipo_de_provocacao(cfg, msgs, i)
        if not tipo:
            continue
        if agora_ms - m["ocorridaEm"] > cfg["max_idade_min"] * 60000:
            descartadas.append({"id": m["id"], "motivo": "velha"})
            continue
        if estado.get("consultas", {}).get(m["id"], 0) >= cfg.get("max_consultas_por_mensagem", CONSULTAS_MAX):
            descartadas.append({"id": m["id"], "motivo": "teto de consultas"})
            continue
        if estado.get("tentativas", {}).get(m["id"], 0) >= TENTATIVAS_MAX:
            descartadas.append({"id": m["id"], "motivo": "tentativas esgotadas"})
            continue
        candidatas.append((m, tipo))
    teto = cfg["max_candidatas_por_lote"]
    for m, _ in candidatas[:-teto] if len(candidatas) > teto else []:
        descartadas.append({"id": m["id"], "motivo": "acima do teto do lote"})
    candidatas = candidatas[-teto:]
    inicio = agora_ms - cfg["janela_min"] * 60000
    janela = [m for m in msgs if m["ocorridaEm"] >= inicio][-cfg["max_msgs"]:]
    na_janela = {m["id"] for m in janela}
    extras = [m for m, _ in candidatas if m["id"] not in na_janela]
    if extras:  # candidata fora das últimas max_msgs entra mesmo assim: sem ela o modelo recebe lista vazia
        janela = sorted(janela + extras, key=lambda m: m["ocorridaEm"])
    return {"novas": novas, "cands": candidatas, "janela": janela, "descartadas": descartadas}


def validar(cfg, plano, decisao):
    """Portão da Decisão: devolve (a_enviar, recusadas). `a_enviar` é [(mensagem, texto)]."""
    refs = {i + 1: m for i, m in enumerate(plano["janela"])}
    candidatas = {m["id"] for m, _ in plano["cands"]}
    if not isinstance(decisao, dict) or not isinstance(decisao.get("respostas"), list) \
            or not isinstance(decisao.get("silencio"), list):
        raise ErroAtento("decisão do modelo fora do esquema")
    ok, recusadas, vistos = [], [], set()
    for r in decisao["respostas"]:
        m, texto = refs.get(r.get("ref")), (r.get("texto") or "").strip()
        if not m or m["id"] not in candidatas:
            recusadas.append((r.get("ref"), "ref fora das candidatas"))
        elif m["id"] in vistos:
            recusadas.append((r["ref"], "ref repetida"))
        elif not texto or len(texto) > cfg["max_chars"]:
            recusadas.append((r["ref"], "texto vazio ou longo demais"))
        elif CPF.search(texto):
            recusadas.append((r["ref"], "parece CPF"))
        elif texto.startswith("--"):  # o cliente do malote lê um valor que começa com `--` como outra flag
            recusadas.append((r["ref"], "texto começa com --"))
        else:
            vistos.add(m["id"])
            ok.append((m, texto))
    refs_candidatas = {i for i, m in refs.items() if m["id"] in candidatas}
    for s in decisao["silencio"]:
        if s.get("ref") not in refs_candidatas:
            recusadas.append((s.get("ref"), "ref de silêncio fora das candidatas"))
    return ok, recusadas


def classificar_decisao(cfg, plano, decisao):
    """A Decisão validada, separada por Candidata. Função pura, usada pelo Tick e pela repetição de um dia.

    Devolve {"ok": [(mensagem, texto)], "recusadas": [(ref, motivo)], "silenciadas": {id: motivo},
    "omitidas": [id], "refs": {ref: mensagem}}. Omitida é a Candidata de que o modelo não falou."""
    ok, recusadas = validar(cfg, plano, decisao)
    refs = {i + 1: m for i, m in enumerate(plano["janela"])}
    candidatas = {m["id"] for m, _ in plano["cands"]}
    silenciadas = {refs[x["ref"]]["id"]: sem_cpf(x.get("motivo")) for x in decisao["silencio"]
                   if x.get("ref") in refs and refs[x["ref"]]["id"] in candidatas}
    recusadas_ids = {refs[r]["id"] for r, _ in recusadas if r in refs}
    decididos = {m["id"] for m, _ in ok}
    omitidas = [m["id"] for m, _ in plano["cands"]
                if m["id"] not in silenciadas and m["id"] not in decididos and m["id"] not in recusadas_ids]
    return {"ok": ok, "recusadas": recusadas, "silenciadas": silenciadas, "omitidas": omitidas, "refs": refs}


def primeiro_nome(cfg, mapa, m):
    if e_propria(cfg, m):
        return cfg["persona_nome"]
    nome = mapa.get(m.get("autorId"))
    return nome.split()[0] if nome else "Participante"


def montar_pedido(cfg, plano, mapa, regras, contexto):
    refs = {m["id"]: i + 1 for i, m in enumerate(plano["janela"])}
    fuso = datetime.timezone(datetime.timedelta(hours=cfg["fuso_horas"]))
    linhas = []
    for m in plano["janela"]:
        hora = datetime.datetime.fromtimestamp(m["ocorridaEm"] / 1000, fuso)
        texto = (m.get("conteudo") or "[mídia]").replace("\n", " ")
        for tok in cfg["persona_tokens"]:
            texto = texto.replace(f"@{tok}", f"@{cfg['persona_nome']}")
        texto = re.sub(r"@\d{6,}", "@alguém", texto)
        linhas.append(f"[{refs[m['id']]}] {hora:%d/%m %H:%M} {primeiro_nome(cfg, mapa, m)}: {texto}")
    avaliar = [f"[{refs[m['id']]}] ({tipo})" for m, tipo in plano["cands"] if m["id"] in refs]
    n = cfg["max_candidatas_por_lote"]
    if cfg.get("pesquisa_web"):
        limites = ("Quando o contexto da pasta não bastar, você pode pesquisar na web e abrir páginas públicas, e "
                   "só isso: não leia arquivos, não grave nada e não envie nada; quem envia é o sistema. Na "
                   "pesquisa e nos endereços que abrir, não coloque nomes de pessoas, telefones nem outros dados "
                   "do grupo.")
    else:
        limites = "Não use ferramentas, não leia arquivos e não envie nada; quem envia é o sistema."
    return (f"{cfg['apresentacao']} {limites}\n\n# Regras\n{regras}\n\n# Contexto da pasta\n{contexto}\n\n"
            f"# Conversa recente (números entre colchetes são as referências)\n" + "\n".join(linhas) +
            "\n\n# Mensagens a avaliar\n" + "\n".join(avaliar) +
            f"\n\nPara cada mensagem a avaliar, decida: responda em 'respostas' (ref e texto pronto para o "
            f"grupo) ou registre em 'silencio' com o motivo. No máximo {n} respostas. "
            + ("Marque `encaminhar` como true quando a resposta mandar a pessoa falar com um humano responsável "
               "sobre o pedido dela, e false nos outros casos, inclusive quando só avisar em geral quem cuida do "
               "quê. " if cfg.get("marcar_encaminhamento") else "")
            + "Devolva só o JSON do esquema.")
