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


ASSINATURAS = (b"%PDF-", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")


def e_binario(dados):
    """Arquivo que não é texto: assinatura de PDF ou imagem, byte nulo ou conteúdo que não é UTF-8. A varredura de
    termos só lê texto, então um binário versionado passaria sem ser olhado."""
    if dados.startswith(ASSINATURAS) or (dados[:4] == b"RIFF" and dados[8:12] == b"WEBP") or b"\0" in dados:
        return True
    try:
        dados.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def binarios_do_historico():
    """Todo binário que já existiu em algum commit (merge e troca de tipo incluídos), mesmo o que saiu da árvore
    depois. Lê os objetos do repositório, não o diff: `git log -p` não mostra o que só entrou num merge."""
    objetos = subprocess.run(["git", "rev-list", "--objects", "--all"], capture_output=True, text=True).stdout
    nome_de, ordem = {}, []
    for linha in objetos.splitlines():
        sha, _, caminho = linha.partition(" ")
        if sha not in nome_de:
            ordem.append(sha)
        nome_de[sha] = nome_de.get(sha) or caminho
    lote = subprocess.run(["git", "cat-file", "--batch"], input="\n".join(ordem).encode() + b"\n",
                          capture_output=True).stdout
    achados, i = [], 0
    while i < len(lote):
        fim = lote.index(b"\n", i)
        cabecalho = lote[i:fim].split()
        if len(cabecalho) != 3:  # `<sha> missing`
            i = fim + 1
            continue
        tamanho = int(cabecalho[2])
        corpo = lote[fim + 1:fim + 1 + tamanho]
        i = fim + 1 + tamanho + 1
        if cabecalho[1] == b"blob" and e_binario(corpo):
            achados.append(("histórico: " + (nome_de.get(cabecalho[0].decode()) or cabecalho[0].decode()), 0,
                            "binário versionado"))
    return achados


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
            with open(arquivo, "rb") as f:
                dados = f.read()
        except OSError:
            continue
        if e_binario(dados):
            achados.append((arquivo, 0, "binário versionado"))
            continue
        achados += varrer_texto(dados.decode("utf-8"), termos, arquivo)
    if "--historico" in argv:
        historico = subprocess.run(["git", "log", "-p", "--all", "--format=%B"], capture_output=True,
                                   text=True, errors="replace").stdout
        achados += varrer_texto(texto_do_historico(historico), termos, "histórico")
        achados += binarios_do_historico()
    for origem, n, o_que in achados:
        print(f"{origem}: {o_que}" if o_que == "binário versionado" else f"{origem}:{n}: {o_que}")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
