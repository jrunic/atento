"""Gatilhos: por que uma mensagem provoca a Persona. Funções puras."""
import re

GATILHOS_DO_PERFIL = ("marcacao", "citacao", "nome", "continuacao")


def e_propria(cfg, m):
    """Fala da Persona. Quando a leitura é pelo acervo dela, a fala é a mensagem enviada."""
    if cfg.get("fala_propria_por_direcao") and m.get("direcao") == "enviada":
        return True
    return m.get("autorId") in cfg["persona_autores"]


def fala_propria_antes(cfg, msgs, i):
    """(instante, autor com quem ela falava) da última fala da Persona antes de msgs[i], ou (None, None).
    Interlocutor = autor humano logo antes do bloco de falas dela."""
    j = i - 1
    while j >= 0 and not e_propria(cfg, msgs[j]):
        j -= 1
    if j < 0:
        return None, None
    ultima = msgs[j]["ocorridaEm"]
    while j >= 0 and e_propria(cfg, msgs[j]):
        j -= 1
    return ultima, (msgs[j]["autorId"] if j >= 0 else None)


def tipo_de_provocacao(cfg, msgs, i):
    """Por que msgs[i] provoca a Persona (marcacao, citacao, nome, continuacao), ou None. Só avalia os Gatilhos
    do Perfil de Disparo do Grupo (`gatilhos`; sem a chave, os quatro), na precedência fixa desta lista."""
    ligados = cfg.get("gatilhos", GATILHOS_DO_PERFIL)
    m = msgs[i]
    texto = m.get("conteudo") or ""
    if "marcacao" in ligados and any(f"@{tok}" in texto for tok in cfg["persona_tokens"]):
        return "marcacao"
    c = m.get("citacao")
    if "citacao" in ligados and c and (c.get("autorId") in cfg["persona_autores"]
                                       or (cfg.get("fala_propria_por_direcao") and c.get("direcao") == "enviada")):
        return "citacao"
    if "nome" in ligados and re.search(cfg["nome_regex"], texto, re.I):
        return "nome"
    if "continuacao" not in ligados:
        return None
    ultima, interlocutor = fala_propria_antes(cfg, msgs, i)
    if (texto and ultima and interlocutor == m.get("autorId")
            and 0 < m["ocorridaEm"] - ultima <= cfg["continuacao_min"] * 60000):
        return "continuacao"
    return None


MENCAO = re.compile(r"@(\d{6,})")


def mencoes_desconhecidas(cfg, texto):
    """Números mencionados (`@` e seis dígitos ou mais) que não estão em `persona_tokens`, sem repetir, na ordem
    em que aparecem. Qualquer um serve de pista: com `persona_tokens` errado, a menção à Persona é uma delas."""
    achados = []
    for numero in MENCAO.findall(texto or ""):
        if numero not in cfg["persona_tokens"] and numero not in achados:
            achados.append(numero)
    return achados
