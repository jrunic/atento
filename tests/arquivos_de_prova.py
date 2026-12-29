"""Arquivos de prova gerados por código: nada de binário versionado, nada de dado real."""
import struct
import zlib


def png_cabecalho(w, h):
    """Só a assinatura e o IHDR: o suficiente para o cabeçalho declarar w x h pixels."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))


def png(w, h):
    """PNG cinza válido, w x h, pequeno em bytes."""
    def bloco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    c = zlib.compressobj(9)
    corpo = b"".join(c.compress(b"\x00" + b"\x80" * w) for _ in range(h)) + c.flush()
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + bloco(b"IDAT", corpo) + bloco(b"IEND", b""))


def pdf_de(objetos):
    saida = bytearray(b"%PDF-1.4\n")
    pos = {}
    for n in sorted(objetos):
        pos[n] = len(saida)
        saida += f"{n} 0 obj\n".encode() + objetos[n] + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {max(pos) + 1}\n0000000000 65535 f \n".encode()
    for n in range(1, max(pos) + 1):
        saida += (f"{pos[n]:010d} 00000 n \n" if n in pos else "0000000000 65535 f \n").encode()
    saida += f"trailer<</Size {max(pos) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(saida)


def _fluxo(dados, extra=b""):
    return b"<<" + extra + b"/Length " + str(len(dados)).encode() + b">>\nstream\n" + dados + b"\nendstream"


def pdf_paginas(n, conteudo, largura=612, altura=792):
    objs = {1: b"<</Type/Catalog/Pages 2 0 R>>", 3: b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"}
    filhos = []
    for i in range(n):
        pag, cont = 10 + 2 * i, 11 + 2 * i
        objs[pag] = (f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {largura} {altura}]/Contents {cont} 0 R"
                     "/Resources<</Font<</F1 3 0 R>>>>>>").encode()
        objs[cont] = _fluxo(conteudo(i))
        filhos.append(f"{pag} 0 R")
    objs[2] = f"<</Type/Pages/Kids[{' '.join(filhos)}]/Count {n}>>".encode()
    return pdf_de(objs)


def pdf_com_texto(n=1):
    return pdf_paginas(n, lambda i: f"BT /F1 12 Tf 72 720 Td (Pagina {i + 1}: texto sintetico de teste) Tj ET".encode())


def pdf_sem_texto(n=3):
    """Só um traço desenhado: nenhum texto para o `pdftotext`."""
    return pdf_paginas(n, lambda i: b"0 0 m 300 300 l S")


def pdf_de_pagina_gigante():
    """675 bytes, uma página de 14400 x 14400 pontos: sem `-scale-to` o `pdftoppm` gasta 1,5 GB."""
    return pdf_paginas(1, lambda i: b"0 0 m 300 300 l S", largura=14400, altura=14400)


def pdf_que_se_expande():
    """Pequeno em bytes, caro para o `pdftotext`: o fluxo comprimido descomprime em dezenas de MB."""
    repetido = zlib.compress(b"BT /F1 8 Tf 10 10 Td (x) Tj ET\n" * 600000)
    objs = {1: b"<</Type/Catalog/Pages 2 0 R>>", 2: b"<</Type/Pages/Kids[10 0 R]/Count 1>>",
            3: b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
            10: b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 11 0 R/Resources<</Font<</F1 3 0 R>>>>>>",
            11: _fluxo(repetido, b"/Filter/FlateDecode")}
    return pdf_de(objs)
