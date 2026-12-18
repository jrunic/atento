"""A configuração alternativa de uma repetição: o que ela pode mudar e onde o dia diverge da base."""
from .erros import ErroAtento

# o que uma alternativa pode mudar: o Perfil de Disparo e seus parâmetros, a Janela, o teto do Lote, a idade máxima,
# o Debounce e o modelo. O resto (Grupo, Persona, regras, pasta, workspace, limites) é o da configuração base.
MUDAM = ("gatilhos", "continuacao_min", "nome_regex", "debounce_s", "max_idade_min", "janela_min", "max_msgs",
         "max_candidatas_por_lote", "modelo")


def conferir_alternativa(base, alternativa):
    """Recusa a alternativa que difere da base em outra coisa que não o Perfil e os parâmetros de leitura. O erro
    nomeia as chaves, nunca os valores."""
    chaves = (set(base) | set(alternativa)) - set(MUDAM)
    diferem = sorted(k for k in chaves if base.get(k) != alternativa.get(k))
    if diferem:
        raise ErroAtento("a configuração alternativa difere da base em: " + ", ".join(diferem)
                         + " (só podem mudar: " + ", ".join(MUDAM) + ")")


def _por_id(relato):
    return {c["id"]: c for c in relato["candidatas"]}


def _resumo(c):
    return {"id": c["id"], "hora_ms": c["hora_ms"], "tipo": c["tipo"], "mensagem": c["mensagem"]}


def diferencas(base, alternativa):
    """Onde dois relatos do mesmo dia divergem: Candidatas que só uma configuração aponta, Gatilhos que diferem e
    Decisões (responder, calar...) que diferem entre as Candidatas das duas."""
    a, b = _por_id(base), _por_id(alternativa)
    comuns = [i for i in a if i in b]
    return {
        "so_na_base": [_resumo(a[i]) for i in a if i not in b],
        "so_na_alternativa": [_resumo(b[i]) for i in b if i not in a],
        "gatilhos_que_diferem": [{**_resumo(a[i]), "base": a[i]["tipo"], "alternativa": b[i]["tipo"]}
                                 for i in comuns if a[i]["tipo"] != b[i]["tipo"]],
        "decisoes_que_diferem": [{**_resumo(a[i]), "base": a[i]["decisao"], "alternativa": b[i]["decisao"]}
                                 for i in comuns if a[i]["decisao"] != b[i]["decisao"]],
    }
