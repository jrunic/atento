"""Anexos de uma consulta: quais entram (quem, quando, quantos, de que tipo e tamanho) e o que se lê dos primeiros
bytes de um arquivo. Funções puras, sem I/O: quem baixa e converte é a borda."""
import re
import struct

ID_VALIDO = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,79}")  # nunca começa com hífen: iria à linha de comando como opção
SEM_CONVERSA = ("audio", "sticker")  # áudio já vem transcrito no texto; figurinha não é pergunta
MOTIVO_COTA = "além do limite por consulta"
EXTENSAO = {"png": "png", "jpeg": "jpg", "webp": "webp", "pdf": "pdf"}


def nome_do_temporario(n, tipo):
    """O nome do arquivo temporário é gerado aqui; o nome que o remetente deu ao arquivo nunca é lido."""
    return f"anexo-{n}.{EXTENSAO[tipo]}"


def _classificar(cfg, a):
    """None se o anexo não faz parte da conversa; (True, None) se entra; (False, motivo) se é omitido."""
    tipo = a.get("tipo")
    if tipo in SEM_CONVERSA:
        return None
    if not isinstance(a.get("id"), str) or not ID_VALIDO.fullmatch(a["id"]):
        return False, "identificador inválido"
    aceitos = cfg["anexos"]
    if tipo == "image" and "imagem" in aceitos:
        pass
    elif tipo == "document" and ("pdf" in aceitos or "imagem" in aceitos):
        pass  # PDF ou foto mandada como documento: só os bytes dizem qual
    else:
        return False, "tipo não aceito"
    if a.get("presenca") != "presente":
        return False, "não chegou"
    tamanho = a.get("tamanho")
    if isinstance(tamanho, bool) or not isinstance(tamanho, int) or tamanho > cfg["anexo_max_bytes"]:
        return False, "grande demais ou sem tamanho"
    return True, None


def escolher(cfg, cands, msgs):
    """Os anexos de uma consulta. `cands` são as mensagens Candidatas e `msgs` tudo o que o Tick leu.

    De cada Candidata entram os anexos da própria mensagem e os da mesma pessoa (mesmo `autorId`, nunca nulo)
    até `anexos_janela_s` antes dela; o que veio depois da pergunta não entra. Cada Candidata tem uma unidade
    primeiro, a da mais nova antes, e só com sobra entram as outras, até `max_anexos`. O mesmo anexo que serve a
    mais de uma Candidata conta uma vez. Devolve {"entregues": [...], "omitidos": [...]}; nenhum campo vem do
    nome que o remetente deu ao arquivo."""
    janela_ms = cfg["anexos_janela_s"] * 1000
    ordem = sorted(cands, key=lambda m: m["ocorridaEm"], reverse=True)
    por_candidata, dados, para, omitidos = {}, {}, {}, {}
    for c in ordem:
        elegiveis = []
        achados = []
        for m in msgs:
            if m["ocorridaEm"] > c["ocorridaEm"] or c["ocorridaEm"] - m["ocorridaEm"] > janela_ms:
                continue
            if m["id"] != c["id"] and (c.get("autorId") is None or m.get("autorId") != c["autorId"]):
                continue
            achados += [(m, a) for a in m.get("anexos") or []]
        achados.sort(key=lambda x: x[0]["ocorridaEm"], reverse=True)
        for m, a in achados:
            r = _classificar(cfg, a)
            if r is None:
                continue
            ok, motivo = r
            chave = a["id"] if ok or motivo != "identificador inválido" else ("invalido", id(a))
            if ok:
                dados.setdefault(a["id"], {"id": a["id"], "tipo": a["tipo"], "tamanho": a["tamanho"],
                                           "mensagemId": m["id"], "autorId": m.get("autorId"),
                                           "ocorridaEm": m["ocorridaEm"]})
                if a["id"] not in elegiveis:
                    elegiveis.append(a["id"])
            else:
                omitidos.setdefault(chave, {"id": None if isinstance(chave, tuple) else a["id"], "motivo": motivo,
                                            "presenca": a.get("presenca"), "mensagemId": m["id"],
                                            "ocorridaEm": m["ocorridaEm"], "para": []})
                if c["id"] not in omitidos[chave]["para"]:
                    omitidos[chave]["para"].append(c["id"])
            if ok:
                para.setdefault(a["id"], [])
                if c["id"] not in para[a["id"]]:
                    para[a["id"]].append(c["id"])
        por_candidata[c["id"]] = elegiveis
    cota, selecionados = cfg["max_anexos"], []
    for c in ordem:  # primeira passada: uma unidade por Candidata
        for aid in por_candidata[c["id"]]:
            if aid in selecionados:
                break
            if len(selecionados) < cota:
                selecionados.append(aid)
            break
    for c in ordem:  # com sobra, as outras
        for aid in por_candidata[c["id"]]:
            if aid not in selecionados and len(selecionados) < cota:
                selecionados.append(aid)
    for aid in dados:
        if aid not in selecionados:
            omitidos[aid] = {"id": aid, "motivo": MOTIVO_COTA, "presenca": "presente",
                             "mensagemId": dados[aid]["mensagemId"], "ocorridaEm": dados[aid]["ocorridaEm"],
                             "para": list(para[aid])}
    return {"entregues": [{**dados[a], "para": para[a]} for a in selecionados], "omitidos": list(omitidos.values())}


def tipo_pelos_bytes(dados):
    """"pdf", "png", "jpeg" ou "webp" pela assinatura no início; qualquer outra coisa, None."""
    if dados.startswith(b"%PDF-"):
        return "pdf"
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if dados.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "webp"
    return None


def dimensoes(dados):
    """(largura, altura) lidas do cabeçalho de PNG, JPEG ou WebP, ou None se não se leem."""
    tipo = tipo_pelos_bytes(dados)
    try:
        if tipo == "png":
            if len(dados) < 24 or dados[12:16] != b"IHDR":
                return None
            return struct.unpack(">II", dados[16:24])
        if tipo == "jpeg":
            return _dimensoes_jpeg(dados)
        if tipo == "webp":
            return _dimensoes_webp(dados)
    except (struct.error, IndexError):
        return None
    return None


LIMITE_DO_CABECALHO = 1024 * 1024  # um JPEG hostil de 50 MiB não segura o Tick lendo marcador por marcador


def _dimensoes_jpeg(d):
    i = 2
    while i + 4 <= min(len(d), LIMITE_DO_CABECALHO):
        if d[i] != 0xFF:
            return None
        while i < LIMITE_DO_CABECALHO and d[i] == 0xFF:  # bytes de enchimento antes do marcador
            i += 1
        if i >= LIMITE_DO_CABECALHO:
            return None
        marcador = d[i]
        i += 1
        if marcador in (0xD8, 0x01) or 0xD0 <= marcador <= 0xD7:
            continue
        tamanho = struct.unpack(">H", d[i:i + 2])[0]
        if 0xC0 <= marcador <= 0xCF and marcador not in (0xC4, 0xC8, 0xCC):
            if i + 7 > len(d):
                return None
            altura, largura = struct.unpack(">HH", d[i + 3:i + 7])
            return largura, altura
        i += tamanho
    return None


def _dimensoes_webp(d):
    fatia = d[12:]
    tipo, corpo = fatia[:4], fatia[8:]
    if tipo == b"VP8X" and len(corpo) >= 10:
        return int.from_bytes(corpo[4:7], "little") + 1, int.from_bytes(corpo[7:10], "little") + 1
    if tipo == b"VP8 " and len(corpo) >= 10 and corpo[3:6] == b"\x9d\x01\x2a":
        return struct.unpack("<H", corpo[6:8])[0] & 0x3FFF, struct.unpack("<H", corpo[8:10])[0] & 0x3FFF
    if tipo == b"VP8L" and len(corpo) >= 5 and corpo[0] == 0x2F:
        bits = int.from_bytes(corpo[1:5], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None


def dentro_do_teto_de_pixels(dados, teto):
    """A imagem declara, no cabeçalho, no máximo `teto` pixels. Dimensão ilegível não passa: o Paseo recusa a
    consulta inteira por uma imagem grande demais."""
    d = dimensoes(dados)
    return d is not None and d[0] > 0 and d[1] > 0 and d[0] * d[1] <= teto
