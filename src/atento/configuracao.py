"""Configuração de um Grupo: um arquivo TOML por Grupo, num diretório de configuração."""
import glob
import os
import re
import shutil
import tomllib

from .erros import ErroAtento

PADROES = {
    "continuacao_min": 5, "debounce_s": 45, "max_idade_min": 20, "janela_min": 60, "max_msgs": 40,
    "max_candidatas_por_lote": 3, "max_consultas_por_mensagem": 3, "max_chars": 700, "fala_propria_por_direcao": True,
    "espera_do_modelo_s": 40, "prazo_total_s": 100, "modo": "default", "retencao_trilha_dias": 30,
    "ambiente": {}, "enviar": False, "pesquisa_web": False,
    "espera_transcricao_s": 0, "marcar_encaminhamento": False, "max_respostas_hora": 6,
    "gatilhos": ["marcacao", "citacao", "nome", "continuacao"],
    # anexos (imagem e PDF): desligado por padrão; os tetos valem só com `anexos` não vazio
    "anexos": [], "max_anexos": 3, "anexo_max_bytes": 5 * 1024 * 1024, "anexo_max_pixels": 25_000_000,
    "max_paginas": 3, "anexo_max_caracteres": 8000, "anexo_max_caracteres_total": 20000, "anexo_conversao_s": 10,
    "anexo_orcamento_s": 30, "anexo_espera_s": 90, "anexos_janela_s": 300,
}
TIPOS_DE_ANEXO = ("imagem", "pdf")
FAIXAS_DE_ANEXO = {  # chave: (mínimo, máximo)
    "max_anexos": (1, 5), "anexo_max_bytes": (1024, 50 * 1024 * 1024), "anexo_max_pixels": (1_000_000, 50_000_000),
    "max_paginas": (1, 5), "anexo_max_caracteres": (100, 30_000), "anexo_max_caracteres_total": (100, 30_000),
    "anexo_conversao_s": (1, 60), "anexo_orcamento_s": (1, 90), "anexo_espera_s": (0, 120),
    "anexos_janela_s": (30, 3600),
}
BINARIOS_DO_PDF = ("pdfinfo", "pdftotext", "pdftoppm")
FOLGA_DA_CHAMADA_S = 15  # a folga que o Atento dá ao `paseo run` além da espera do modelo
RESERVA_DO_FIM_S = 15    # o que sobra do prazo para arquivar o agente e pedir o Envio
OBRIGATORIOS = ["nome", "conversa_id", "endereco", "persona_nome", "persona_tokens", "persona_autores",
                "apresentacao", "fuso_horas", "pasta", "regras", "workspace", "provider", "modelo"]
CHAVES_CONHECIDAS = set(PADROES) | set(OBRIGATORIOS) | {"configuracao_envio", "nome_regex"}
GATILHOS = ("marcacao", "citacao", "nome", "continuacao")
NOME_DO_ARQUIVO_GLOBAL = "atento.toml"
CHAVES_GLOBAIS = {"max_respostas_hora_total"}
TETO_TOTAL_PADRAO = 12


def diretorio_de_configuracao():
    home = os.environ.get("ATENTO_HOME")
    if home:
        return os.path.join(home, "configuracao")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "atento")


def _ler(caminho):
    try:
        with open(caminho, "rb") as f:
            return tomllib.load(f)
    except (OSError, ValueError) as e:  # ValueError: TOML malformado e arquivo que não é UTF-8
        raise ErroAtento(f"configuração ilegível em {caminho}: {type(e).__name__}")


def _validar(bruto):
    """Configuração do Grupo com os padrões por baixo. Qualquer defeito levanta ErroAtento, dizendo qual."""
    cfg = {**PADROES, **bruto}
    faltam = [k for k in OBRIGATORIOS if k not in cfg]
    if faltam:
        raise ErroAtento(f"configuração sem: {', '.join(faltam)}")
    desconhecidas = sorted(set(bruto) - CHAVES_CONHECIDAS)
    if desconhecidas:
        raise ErroAtento(f"configuração com chave desconhecida: {', '.join(desconhecidas)}")
    _validar_nome(cfg)
    _validar_envio(cfg)
    _validar_pesquisa(cfg)
    _validar_teto_de_consultas(cfg)
    _validar_anexos(cfg)
    _validar_perfil(cfg)
    return cfg


def carregar_configuracao(caminho):
    """Configuração do Grupo com os padrões por baixo. Defeito levanta ErroAtento."""
    return _validar(_ler(caminho))


def _validar_nome(cfg):
    """O `nome` vira pasta de estado e arquivo de Parada: tem de ser texto, sem separador, sem ponto no início
    (os arquivos do contador ficam na mesma pasta com nome que começa com ponto) e diferente de PARAR."""
    nome = cfg["nome"]
    if not isinstance(nome, str) or not nome.strip():
        raise ErroAtento("`nome` deve ser um texto não vazio")
    if "/" in nome or "\\" in nome or nome.startswith("."):
        raise ErroAtento("`nome` não pode ter separador de caminho nem começar com ponto")
    if nome.casefold() == "parar":
        raise ErroAtento("`nome` não pode ser PARAR: é o nome do arquivo da Parada de Emergência")


def _validar_perfil(cfg):
    """O Perfil de Disparo: lista dos Gatilhos ligados. `nome_regex` só é exigida (e conferida) com `nome` ligado."""
    g = cfg["gatilhos"]
    if not isinstance(g, list) or not g or any(not isinstance(x, str) for x in g):
        raise ErroAtento(f"`gatilhos` deve ser uma lista não vazia de: {', '.join(GATILHOS)}")
    for x in g:
        if x not in GATILHOS:
            raise ErroAtento(f"`gatilhos` com valor desconhecido: {x}")
    if len(set(g)) != len(g):
        raise ErroAtento("`gatilhos` com valor repetido")
    if "nome" in g:
        expressao = cfg.get("nome_regex")
        if not isinstance(expressao, str) or not expressao:
            raise ErroAtento("com o Gatilho `nome` ligado, `nome_regex` é obrigatória")
        try:
            re.compile(expressao)
        except re.error:
            raise ErroAtento("`nome_regex` não é uma expressão válida")


def _validar_pesquisa(cfg):
    """Mesmo motivo do envio: `pesquisa_web = "false"` não pode ligar a pesquisa."""
    for chave in ("pesquisa_web", "marcar_encaminhamento"):
        if not isinstance(cfg[chave], bool):
            raise ErroAtento(f"`{chave}` deve ser true ou false, sem aspas")
    espera = cfg["espera_transcricao_s"]
    if isinstance(espera, bool) or not isinstance(espera, int) or espera < 0:
        raise ErroAtento("`espera_transcricao_s` deve ser um inteiro, zero ou maior")


def _validar_teto_de_consultas(cfg):
    teto = cfg["max_consultas_por_mensagem"]
    if isinstance(teto, bool) or not isinstance(teto, int) or not 1 <= teto <= 20:
        raise ErroAtento("`max_consultas_por_mensagem` deve ser um inteiro de 1 a 20")


def _validar_anexos(cfg):
    """`anexos` é a lista dos tipos aceitos e liga o bloco todo; vazia, os tetos só precisam ter tipo e faixa certos."""
    tipos = cfg["anexos"]
    if not isinstance(tipos, list) or any(not isinstance(t, str) or t not in TIPOS_DE_ANEXO for t in tipos) \
            or len(set(tipos)) != len(tipos):
        raise ErroAtento("`anexos` deve ser uma lista, sem repetição, com " + " e/ou ".join(
            f'"{t}"' for t in TIPOS_DE_ANEXO))
    for chave, (minimo, maximo) in FAIXAS_DE_ANEXO.items():
        v = cfg[chave]
        if isinstance(v, bool) or not isinstance(v, int) or not minimo <= v <= maximo:
            raise ErroAtento(f"`{chave}` deve ser um inteiro de {minimo} a {maximo}")
    if not tipos:
        return  # sem anexos nada abaixo vale: o Grupo antigo segue rodando como estava
    if cfg["anexos_janela_s"] > cfg["janela_min"] * 60:
        raise ErroAtento("`anexos_janela_s` (segundos) não pode passar de `janela_min` (minutos) vezes 60")
    if cfg["anexo_orcamento_s"] >= cfg["prazo_total_s"]:
        raise ErroAtento("`anexo_orcamento_s` deve ser menor que `prazo_total_s`")
    folga = cfg["prazo_total_s"] - (cfg["espera_do_modelo_s"] + FOLGA_DA_CHAMADA_S + RESERVA_DO_FIM_S)
    if folga < cfg["anexo_conversao_s"]:
        raise ErroAtento(f"com `anexos`, `prazo_total_s` ({cfg['prazo_total_s']}) tem de passar de `espera_do_modelo_s` "
                         f"({cfg['espera_do_modelo_s']}) mais {FOLGA_DA_CHAMADA_S + RESERVA_DO_FIM_S} s de reserva em pelo "
                         f"menos `anexo_conversao_s` ({cfg['anexo_conversao_s']}): hoje sobram {max(0, folga)} s, e nenhum "
                         "arquivo seria entregue")
    if cfg["anexo_conversao_s"] > cfg["anexo_orcamento_s"]:
        raise ErroAtento("`anexo_conversao_s` não pode passar de `anexo_orcamento_s`")
    if cfg["anexo_espera_s"] >= cfg["max_idade_min"] * 60:
        raise ErroAtento("`anexo_espera_s` deve ser menor que `max_idade_min` (em segundos)")
    if "pdf" in tipos:
        faltam = [b for b in BINARIOS_DO_PDF if not shutil.which(b)]
        if faltam:
            raise ErroAtento(f"`anexos` com \"pdf\" precisa do poppler no PATH; falta: {', '.join(faltam)}")


def _validar_envio(cfg):
    """O envio é um ato explícito: tipo errado aborta antes de ler qualquer coisa. Texto não vazio é
    verdadeiro em muita linguagem, e `enviar = "false"` ligaria o envio sem querer."""
    if not isinstance(cfg["enviar"], bool):
        raise ErroAtento("`enviar` deve ser true ou false, sem aspas")
    teto = cfg["max_respostas_hora"]
    if isinstance(teto, bool) or not isinstance(teto, int) or teto < 1:
        raise ErroAtento("`max_respostas_hora` deve ser um inteiro maior que zero")
    envio = cfg.get("configuracao_envio")
    if cfg["enviar"] and not (isinstance(envio, str) and envio.strip()):
        raise ErroAtento("`enviar = true` exige `configuracao_envio`, a Configuração do malote que envia")


def carregar_global(diretorio):
    """O arquivo global (`atento.toml`), opcional: hoje só o teto do Limite Total. Sem ele vale o padrão."""
    caminho = os.path.join(diretorio, NOME_DO_ARQUIVO_GLOBAL)
    if not os.path.exists(caminho):
        return {"max_respostas_hora_total": TETO_TOTAL_PADRAO}
    bruto = _ler(caminho)
    desconhecidas = sorted(set(bruto) - CHAVES_GLOBAIS)
    if desconhecidas:
        dica = " (é o arquivo global; um Grupo com esse nome de arquivo precisa ser renomeado)" if "nome" in bruto else ""
        raise ErroAtento(f"{NOME_DO_ARQUIVO_GLOBAL} com chave desconhecida: {', '.join(desconhecidas)}{dica}")
    cfg = {"max_respostas_hora_total": TETO_TOTAL_PADRAO, **bruto}
    teto = cfg["max_respostas_hora_total"]
    if isinstance(teto, bool) or not isinstance(teto, int) or teto < 1:
        raise ErroAtento("`max_respostas_hora_total` deve ser um inteiro maior que zero")
    return cfg


def listar_grupos(diretorio):
    """Os Grupos do diretório, na ordem alfabética do nome do arquivo. Cada entrada traz `arquivo`, `cfg` (ou None),
    `bruto` (o que o arquivo tinha, para a conferência de conflitos) e `erro` (ou None). Erro de um arquivo é daquele
    Grupo: os outros seguem."""
    arquivos = [a for a in sorted(glob.glob(os.path.join(diretorio, "*.toml")))
                if os.path.basename(a) != NOME_DO_ARQUIVO_GLOBAL]
    if not arquivos:
        dica = (f" ({NOME_DO_ARQUIVO_GLOBAL} é o arquivo global, não um Grupo: renomeie o arquivo do Grupo)"
                if os.path.exists(os.path.join(diretorio, NOME_DO_ARQUIVO_GLOBAL)) else "")
        raise ErroAtento(f"nenhuma configuração de Grupo em {diretorio}{dica}")
    entradas = []
    for a in arquivos:
        nome = os.path.basename(a)
        try:
            bruto = _ler(a)
        except ErroAtento as e:
            entradas.append({"arquivo": nome, "cfg": None, "bruto": {}, "erro": e})
            continue
        try:
            entradas.append({"arquivo": nome, "cfg": _validar(bruto), "bruto": bruto, "erro": None})
        except ErroAtento as e:
            entradas.append({"arquivo": nome, "cfg": None, "bruto": bruto, "erro": e})
    return entradas
