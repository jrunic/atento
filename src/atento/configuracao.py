"""Configuração de um Grupo: um arquivo TOML por Grupo, num diretório de configuração."""
import glob
import os
import tomllib

from .erros import ErroAtento

PADROES = {
    "continuacao_min": 5, "debounce_s": 45, "max_idade_min": 20, "janela_min": 60, "max_msgs": 40,
    "max_candidatas_por_lote": 3, "max_chars": 700, "fala_propria_por_direcao": True,
    "espera_do_modelo_s": 40, "prazo_total_s": 100, "modo": "default", "retencao_trilha_dias": 30,
    "ambiente": {},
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
    return cfg


def carregar_do_diretorio(diretorio):
    """Neste ciclo o diretório tem exatamente um Grupo."""
    arquivos = sorted(glob.glob(os.path.join(diretorio, "*.toml")))
    if not arquivos:
        raise ErroAtento(f"nenhuma configuração de Grupo em {diretorio}")
    if len(arquivos) > 1:
        raise ErroAtento(f"esta versão atende um Grupo por diretório; há {len(arquivos)} em {diretorio}")
    return carregar_configuracao(arquivos[0])
