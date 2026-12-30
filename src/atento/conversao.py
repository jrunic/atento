"""Baixar, conferir e converter os anexos escolhidos: imagem passa pelo cabeçalho, PDF vira texto (`pdftotext`) ou
imagem das páginas (`pdftoppm`). Toda falha de um anexo o omite, com o motivo; nada aqui aborta o Tick.

O poppler roda com limite de memória e de tamanho de arquivo, sem despejo de memória (core), com a saída em arquivo e
o erro descartado: o que ele escreve nunca chega ao relato nem ao log. O código de saída não prova uma conversão (o
`pdftoppm` sem memória sai 0 com um PNG de 1 x 1), então a página convertida é conferida pelas dimensões."""
import os
import re
import resource
import subprocess
import sys
import time
import unicodedata

from . import anexos as an

LIMITE_MEMORIA = 512 * 1024 * 1024
LIMITE_ARQUIVO = 64 * 1024 * 1024
LADO_DA_PAGINA = 1500
TEXTO_MINIMO = 20  # abaixo disto o PDF "não tem texto": vai como imagem
PAGINAS = re.compile(rb"^Pages:\s+(\d+)\s*$", re.M)


class Omitir(Exception):
    """O anexo não entra; a mensagem é o motivo que o pedido diz ao modelo."""


def _limites():
    resource.setrlimit(resource.RLIMIT_AS, (LIMITE_MEMORIA, LIMITE_MEMORIA))
    # 1 byte, não 0: com `core_pattern` apontando para um programa (o Apport do Ubuntu), o limite 0 não vale e o
    # relatório de falha leva a memória do processo, onde fica o conteúdo do PDF. 1 byte não deixa nada para gravar.
    resource.setrlimit(resource.RLIMIT_CORE, (1, 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITE_ARQUIVO, LIMITE_ARQUIVO))


def _tempo(fim, relogio, teto):
    """Segundos para o próximo processo: o teto de uma conversão, limitado pelo que resta do orçamento."""
    t = min(teto, fim - relogio())
    if t <= 0:
        raise Omitir("tempo esgotado")
    return t


def _poppler(args, timeout, saida):
    """Roda um binário do poppler; `saida` é o arquivo que recebe a saída padrão. Devolve o código de saída."""
    try:
        with open(saida, "wb") as f:
            return subprocess.run(args, stdout=f, stderr=subprocess.DEVNULL, timeout=timeout,
                                  preexec_fn=_limites).returncode
    except subprocess.TimeoutExpired:
        raise Omitir("conversão estourou o tempo")
    except OSError:
        raise Omitir("conversão indisponível")


def _paginas(arquivo, pasta, timeout):
    saida = os.path.join(pasta, "info.txt")
    if _poppler(["pdfinfo", arquivo], timeout, saida) != 0:
        raise Omitir("PDF ilegível")
    with open(saida, "rb") as f:
        achados = PAGINAS.findall(f.read(1024 * 1024))
    # a última ocorrência: o título do PDF vem antes de `Pages:` e pode trazer uma linha que se parece com ela
    if not achados or int(achados[-1]) < 1:
        raise Omitir("PDF ilegível")
    return int(achados[-1])


def _limpo(texto):
    """Sem caracteres de controle, de formatação (bidi, largura zero) nem separadores de linha ou de parágrafo
    do Unicode: só o `\\n` e o `\\t` ficam. Quem prefixa cada linha do texto conta com isso."""
    return "".join(c for c in texto if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Zl", "Zp"))


def _texto(arquivo, pasta, ate, timeout, limite):
    """(texto limpo, se havia mais texto do que se leu)."""
    saida = os.path.join(pasta, "texto.txt")
    if _poppler(["pdftotext", "-l", str(ate), "-layout", arquivo, "-"], timeout, saida) != 0:
        raise Omitir("PDF ilegível")
    lidos = limite * 4 + 4  # UTF-8 tem até 4 bytes por caractere
    with open(saida, "rb") as f:
        bruto = f.read(lidos)
    return _limpo(bruto.decode("utf-8", errors="replace")), os.path.getsize(saida) > lidos


def _imagens_do_pdf(arquivo, pasta, n, ate, timeout):
    prefixo = os.path.join(pasta, f"pagina-{n}")
    try:
        rc = _poppler(["pdftoppm", "-scale-to", str(LADO_DA_PAGINA), "-l", str(ate), "-png", arquivo, prefixo],
                      timeout, os.devnull)
    finally:  # a saída parcial (de um erro, de um estouro de tempo ou de falta de memória) não fica no disco
        achados = sorted(f for f in os.listdir(pasta) if re.fullmatch(rf"pagina-{n}-0*\d+\.png", f))
        saida = [os.path.join(pasta, nome) for nome in achados]
        if sys.exc_info()[0] is not None:
            for caminho in saida:
                os.remove(caminho)
    try:
        if rc != 0:
            raise Omitir("conversão falhou")
        for caminho in saida[:ate]:
            with open(caminho, "rb") as f:
                dados = f.read(65536)
            d = an.dimensoes(dados)
            if d is None or max(d) != LADO_DA_PAGINA or os.path.getsize(caminho) < 100:
                raise Omitir("conversão falhou")  # inclui o PNG de 1 x 1 que o pdftoppm sem memória grava saindo 0
        if len(saida) < ate:
            raise Omitir("conversão falhou")
    except Omitir:
        for caminho in saida:  # a saída parcial não fica no disco
            os.remove(caminho)
        raise
    return saida[:ate]


NOMES_DO_ATENTO = re.compile(r"anexo-\d+\.(?:bin|png|jpg|webp|pdf)|pagina-\d+-\d+\.png|info\.txt|texto\.txt")


def esvaziar(pasta):
    """Apaga os arquivos que o Atento gera numa pasta de anexos (`anexo-N.*`, `pagina-N-M.png`, `info.txt`,
    `texto.txt`) e só esses. Não segue atalho (nem o da pasta), não entra em subpasta e não levanta: devolve os nomes
    que não conseguiu apagar. Pasta que não existe não é erro."""
    if os.path.islink(pasta):
        return []
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return []
    falhas = []
    for nome in nomes:
        caminho = os.path.join(pasta, nome)
        if NOMES_DO_ATENTO.fullmatch(nome) and not os.path.isdir(caminho):
            try:
                os.unlink(caminho)
            except OSError:
                falhas.append(nome)
    return falhas


def _preparar_pasta(pasta):
    """A pasta é só deste Grupo e nasce vazia a cada preparo: sobra de um PDF anterior (`pagina-1-01.png` ordena
    antes de `pagina-1-1.png`) seria entregue como se fosse do PDF novo. Atalho no lugar da pasta não se segue."""
    if os.path.islink(pasta):
        raise Omitir("pasta de anexos inválida")
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    os.chmod(pasta, 0o700)
    esvaziar(pasta)


def preparar(cfg, unidades, pasta, midia, relogio=time.monotonic):
    """Prepara as unidades escolhidas, em ordem. `midia(id, caminho, timeout)` baixa um anexo (levanta se falhar).

    Devolve {"imagens": [...], "textos": [...], "omitidos": [...]}. Cada entrada traz o `id` e o `para` (as
    Candidatas a que serve). A cota é `max_anexos` unidades: uma imagem, um texto de PDF ou uma página de PDF em
    imagem conta uma; um PDF sem texto reserva uma unidade para cada anexo que ainda vem e leva as páginas que sobram.
    O orçamento de tempo vale para o preparo inteiro: cada download e cada conversão leva no máximo o que resta.
    """
    fim = relogio() + cfg["anexo_orcamento_s"]
    try:
        _preparar_pasta(pasta)
    except (Omitir, OSError) as e:
        motivo = str(e) if isinstance(e, Omitir) else "pasta de anexos indisponível"
        return {"imagens": [], "textos": [],
                "omitidos": [{"id": u["id"], "motivo": motivo, "para": u["para"]} for u in unidades]}
    cota, caracteres = cfg["max_anexos"], cfg["anexo_max_caracteres_total"]
    imagens, textos, omitidos = [], [], []
    usadas = 0
    for n, u in enumerate(unidades, 1):
        restantes_depois = len(unidades) - n
        try:
            if usadas >= cota:
                raise Omitir(an.MOTIVO_COTA)
            bruto = os.path.join(pasta, f"anexo-{n}.bin")
            try:
                midia(u["id"], bruto, _tempo(fim, relogio, 25))
            except Omitir:
                raise
            except Exception:
                raise Omitir("não baixou")
            if not os.path.isfile(bruto) or os.path.getsize(bruto) > cfg["anexo_max_bytes"]:
                raise Omitir("grande demais")
            with open(bruto, "rb") as f:
                dados = f.read()
            tipo = an.tipo_pelos_bytes(dados)
            if tipo is None or (tipo == "pdf" and "pdf" not in cfg["anexos"]) or \
                    (tipo != "pdf" and "imagem" not in cfg["anexos"]):
                raise Omitir("tipo não aceito")
            arquivo = os.path.join(pasta, an.nome_do_temporario(n, tipo))
            os.replace(bruto, arquivo)
            if tipo != "pdf":
                if not an.dentro_do_teto_de_pixels(dados, cfg["anexo_max_pixels"]):
                    raise Omitir("imagem grande demais")
                imagens.append({"id": u["id"], "para": u["para"], "caminho": arquivo, "pagina": None})
                usadas += 1
                continue
            conversao = cfg["anexo_conversao_s"]
            total = _paginas(arquivo, pasta, _tempo(fim, relogio, conversao))
            ate = min(total, cfg["max_paginas"])
            texto, mais = _texto(arquivo, pasta, ate, _tempo(fim, relogio, conversao), cfg["anexo_max_caracteres"])
            if len(re.sub(r"\s", "", texto)) >= TEXTO_MINIMO:
                limite = min(cfg["anexo_max_caracteres"], caracteres)
                if limite <= 0:
                    raise Omitir("sem espaço para mais texto")
                cortado = mais or len(texto) > limite
                texto = texto[:limite]
                caracteres -= len(texto)
                textos.append({"id": u["id"], "para": u["para"], "texto": texto,
                               "paginas": {"de": 1, "ate": ate, "total": total}, "cortado": cortado})
                usadas += 1
                continue
            sobra = cota - usadas - restantes_depois
            quantas = max(1, min(ate, sobra))
            caminhos = _imagens_do_pdf(arquivo, pasta, n, quantas, _tempo(fim, relogio, conversao))
            paginas = {"de": 1, "ate": quantas, "total": total}
            for i, c in enumerate(caminhos, 1):
                imagens.append({"id": u["id"], "para": u["para"], "caminho": c, "pagina": i, "paginas": paginas})
            usadas += len(caminhos)
        except Omitir as o:
            omitidos.append({"id": u["id"], "motivo": str(o), "para": u["para"]})
        except Exception as e:  # nenhuma falha de um anexo derruba o Tick: o tipo do erro, nunca a mensagem
            omitidos.append({"id": u["id"], "motivo": f"falha ({type(e).__name__})", "para": u["para"]})
    return {"imagens": imagens, "textos": textos, "omitidos": omitidos}
