#!/usr/bin/env python3
"""Varredura anti-vazamento: procura nos arquivos versionados os termos que não podem estar num repo público.

Uso: python3 scripts/varredura.py <lista-de-termos.txt> [--historico]

A lista (um termo por linha, `#` comenta) fica FORA do repositório, com o mantenedor. Além dela, a
varredura sempre procura caminho absoluto de usuário e e-mail. `--historico` varre também o que já foi
commitado (mensagem e diff, sem o autor), não só a árvore atual. Saída 1 se achar algo.
"""
import re
import subprocess
import sys

PADROES_FIXOS = [
    ("caminho absoluto de usuário", re.compile(r"(?:/" + "home|/" + r"Users)/[A-Za-z0-9._-]+")),
    # Dado numérico real: telefone com DDI 55 e endereço de grupo ou de conta. Dado sintético se marca com
    # 8 ou mais zeros seguidos (exemplos/grupo.toml segue essa convenção) e não é achado.
    ("telefone", re.compile(r"(?<!\d)(?!\d*0{8})55\d{10,11}(?!\d)")),
    ("endereço numérico de grupo ou conta", re.compile(r"(?<!\d)(?!\d*0{8})\d{10,}@(?:g\.us|lid|s\.whatsapp\.net)")),
    ("e-mail", re.compile(r"[A-Za-z0-9._%+-]+@(?!g\.us\b)[A-Za-z0-9.-]+\.[a-z]{2,}")),
]


def ler_termos(caminho):
    with open(caminho, encoding="utf-8") as f:
        return [t.strip() for t in f if t.strip() and not t.lstrip().startswith("#")]


def como_padrao(termo):
    """O termo como palavra inteira, sem diferenciar caixa. Termo que termina em símbolo (`prefixo-`) casa como prefixo."""
    antes = r"(?<!\w)" if re.match(r"\w", termo[0]) else ""
    depois = r"(?!\w)" if re.match(r"\w", termo[-1]) else ""
    return re.compile(antes + re.escape(termo) + depois, re.IGNORECASE)


def varrer_texto(texto, termos, origem=""):
    """[(origem, linha, o que achou)] para cada ocorrência de termo da lista ou padrão fixo."""
    achados = []
    padroes = [(t, como_padrao(t)) for t in termos]
    for n, linha in enumerate(texto.splitlines(), 1):
        for termo, padrao in padroes:
            if padrao.search(linha):
                achados.append((origem, n, termo))
        for nome, padrao in PADROES_FIXOS:
            if padrao.search(linha):
                achados.append((origem, n, nome))
    return achados


def texto_do_historico(saida_do_git):
    """O histórico sem as linhas de coautoria: a identidade de quem commita é decisão do mantenedor."""
    return "\n".join(l for l in saida_do_git.splitlines() if not l.startswith("Co-Authored-By:"))


def arquivos_versionados():
    saida = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
    return [a for a in saida.split("\0") if a]


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    termos = ler_termos(argv[0])
    achados = []
    for arquivo in arquivos_versionados():
        try:
            with open(arquivo, encoding="utf-8") as f:
                achados += varrer_texto(f.read(), termos, arquivo)
        except (UnicodeDecodeError, OSError):
            continue
    if "--historico" in argv:
        historico = subprocess.run(["git", "log", "-p", "--all", "--format=%B"], capture_output=True,
                                   text=True).stdout
        achados += varrer_texto(texto_do_historico(historico), termos, "histórico")
    for origem, n, o_que in achados:
        print(f"{origem}:{n}: {o_que}")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
