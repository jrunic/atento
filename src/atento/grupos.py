"""Vários Grupos num Tick: a conferência de conflitos entre eles. Funções puras (só caminho, sem tocar o disco)."""
import os


def _dados(entrada):
    return entrada["cfg"] or entrada["bruto"]


def _repetidos(entradas, campo, normalizar=lambda v: v):
    vistos, achados = {}, []
    for e in entradas:
        v = _dados(e).get(campo)
        if not isinstance(v, str) or not v:
            continue
        chave = normalizar(v)
        if chave in vistos:
            achados.append(f"{vistos[chave]} e {e['arquivo']} repetem `{campo}`")
        else:
            vistos[chave] = e["arquivo"]
    return achados


def _dentro(a, b):
    """`a` é `b` ou está dentro de `b`."""
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def conflitos_entre_grupos(entradas):
    """Motivos pelos quais o conjunto de Grupos não pode rodar: dois Grupos com o mesmo `nome` (sem distinguir
    maiúscula), `endereco`, `conversa_id`, `workspace` ou `pasta` (pelo caminho real; uma dentro da outra também
    conta). O Grupo cuja configuração abriu e não passou na validação entra com o que dele se conhece."""
    motivos = []
    motivos += _repetidos(entradas, "nome", str.casefold)
    for campo in ("endereco", "conversa_id", "workspace"):
        motivos += _repetidos(entradas, campo)
    pastas = [(e["arquivo"], os.path.realpath(_dados(e)["pasta"])) for e in entradas
              if isinstance(_dados(e).get("pasta"), str) and _dados(e)["pasta"]]
    for i, (a, pa) in enumerate(pastas):
        for b, pb in pastas[i + 1:]:
            if _dentro(pa, pb) or _dentro(pb, pa):
                motivos.append(f"{a} e {b} repetem `pasta` (a mesma ou uma dentro da outra)")
    return motivos
