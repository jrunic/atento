"""Configuração de um Grupo: um arquivo TOML por Grupo, num diretório de configuração."""
import glob
import os
import tomllib

from .erros import ErroAtento

PADROES = {
    "continuacao_min": 5, "debounce_s": 45, "max_idade_min": 20, "janela_min": 60, "max_msgs": 40,
    "max_candidatas_por_lote": 3, "max_chars": 700, "fala_propria_por_direcao": True,
    "espera_do_modelo_s": 40, "prazo_total_s": 100, "modo": "default", "retencao_trilha_dias": 30,
    "ambiente": {}, "enviar": False, "max_respostas_hora": 6,
}
OBRIGATORIOS = ["nome", "conversa_id", "endereco", "persona_nome", "persona_tokens", "persona_autores",
                "nome_regex", "apresentacao", "fuso_horas", "pasta", "regras", "workspace", "provider",
                "modelo"]


def diretorio_de_configuracao():
    home = os.environ.get("ATENTO_HOME")
    if home:
        return os.path.join(home, "configuracao")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "atento")


def carregar_configuracao(caminho):
    """Configuração do Grupo com os padrões por baixo. Campo obrigatório faltando levanta ErroAtento."""
    try:
        with open(caminho, "rb") as f:
            cfg = {**PADROES, **tomllib.load(f)}
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ErroAtento(f"configuração ilegível em {caminho}: {type(e).__name__}")
    faltam = [k for k in OBRIGATORIOS if k not in cfg]
    if faltam:
        raise ErroAtento(f"configuração sem: {', '.join(faltam)}")
    _validar_envio(cfg)
    return cfg


def _validar_envio(cfg):
    """O envio é um ato explícito: tipo errado aborta antes de ler qualquer coisa. Texto não vazio é
    verdadeiro em muita linguagem, e `enviar = "false"` ligaria o envio sem querer."""
    if cfg["nome"] == "PARAR":
        raise ErroAtento("`nome` não pode ser PARAR: é o nome do arquivo da Parada de Emergência")
    if not isinstance(cfg["enviar"], bool):
        raise ErroAtento("`enviar` deve ser true ou false, sem aspas")
    teto = cfg["max_respostas_hora"]
    if isinstance(teto, bool) or not isinstance(teto, int) or teto < 1:
        raise ErroAtento("`max_respostas_hora` deve ser um inteiro maior que zero")
    envio = cfg.get("configuracao_envio")
    if cfg["enviar"] and not (isinstance(envio, str) and envio.strip()):
        raise ErroAtento("`enviar = true` exige `configuracao_envio`, a Configuração do malote que envia")


def carregar_do_diretorio(diretorio):
    """Neste ciclo o diretório tem exatamente um Grupo."""
    arquivos = sorted(glob.glob(os.path.join(diretorio, "*.toml")))
    if not arquivos:
        raise ErroAtento(f"nenhuma configuração de Grupo em {diretorio}")
    if len(arquivos) > 1:
        raise ErroAtento(f"esta versão atende um Grupo por diretório; há {len(arquivos)} em {diretorio}")
    return carregar_configuracao(arquivos[0])
