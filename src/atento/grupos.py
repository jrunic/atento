"""Vários Grupos num Tick: conflitos entre eles, conferência do workspace e o percurso (isolado) dos Grupos."""
import json
import os

from . import configuracao
from .erros import ErroAtento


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


def conferir_workspace(cfg, workspaces):
    """O workspace do Paseo declarado existe e o diretório dele é a `pasta` do Grupo. `workspaces` é o que o Paseo
    lista: {identificador: diretório}. O erro não leva texto do Grupo."""
    ident = cfg["workspace"]
    if ident not in workspaces:
        raise ErroAtento(f"o workspace {ident} não existe no Paseo (ou está arquivado)")
    if os.path.realpath(workspaces[ident]) != os.path.realpath(cfg["pasta"]):
        raise ErroAtento(f"o workspace {ident} não é a pasta do Grupo")


def _com_atividade(relato):
    return bool(relato["candidatas"] or relato["descartadas"] or relato["expiradas"] or relato["reiniciou"]
                or relato["enviadas"] or relato["limite"] or relato["limite_total"] or relato["retomada"]
                or relato["edicoes_ignoradas"])


def percorrer(diretorio, rodar, parada_global):
    """Percorre os Grupos do diretório, um por vez, e devolve (código de saída, linhas de saída, linhas de erro).

    `rodar(cfg, teto_total)` roda o Tick de um Grupo e devolve o relato (ou {"parado": True} quando a Parada de
    Emergência o impediu antes do Tick); qualquer exceção é daquele Grupo e os outros seguem. A Parada global vence
    o erro de configuração e o conflito. Conflito entre Grupos e erro do arquivo global abortam o Tick todo."""
    saida, erro = [], []
    try:
        entradas = configuracao.listar_grupos(diretorio)
        global_ = configuracao.carregar_global(diretorio)
    except ErroAtento as e:
        if parada_global():
            return 0, ["parado=emergencia"], []
        return 1, [], [f"atento: {e}"]
    parou_global = parada_global()
    conflitos = [] if parou_global else conflitos_entre_grupos(entradas)
    if conflitos:
        return 1, [], [f"atento: conflito entre Grupos: {m}" for m in conflitos]
    for e in entradas:
        if e["erro"]:
            if not parada_global():  # sob a Parada global o arquivo com erro não é falha
                erro.append(f"atento: {e['arquivo']}: {e['erro']}")
            continue
        cfg = e["cfg"]
        try:
            relato = rodar(cfg, global_["max_respostas_hora_total"])
        except ErroAtento as ex:
            erro.append(f"atento: grupo {cfg['nome']}: {ex}")
            continue
        except Exception as ex:  # o que o Atento não previu é daquele Grupo, e só se diz o tipo
            erro.append(f"atento: grupo {cfg['nome']}: erro inesperado ({type(ex).__name__})")
            continue
        if relato.get("limite_total"):  # o descarte já aconteceu, mesmo que a Parada tenha chegado no meio do Tick
            erro.append(f"atento: grupo {cfg['nome']}: Limite Total descartou {relato['limite_total']} Resposta(s)"
                        " ou Candidata(s)")
        if relato["parado"]:
            if parada_global():
                parou_global = True
            else:
                saida.append(f"parado=emergencia grupo={cfg['nome']}")
            continue
        if _com_atividade(relato):
            saida.append(json.dumps({"grupo": cfg["nome"], **relato, "descartadas": len(relato["descartadas"])},
                                    ensure_ascii=False))
    if parou_global:
        saida.append("parado=emergencia")
    return (1 if erro else 0), saida, erro
