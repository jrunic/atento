"""Estado de um Grupo em disco: só do usuário, gravado de forma atômica, sem texto de mensagem."""
import json
import os

from .erros import ErroAtento


def diretorio_de_estado(cfg):
    home = os.environ.get("ATENTO_HOME")
    if home:
        return os.path.join(home, "estado", cfg["nome"])
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "atento", cfg["nome"])


def carregar_estado(caminho):
    """Estado do Grupo, ou {} se não existe. Arquivo ilegível levanta ErroAtento."""
    if not os.path.exists(caminho):
        return {}
    try:
        with open(caminho) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise ErroAtento(f"estado ilegível em {caminho}: {type(e).__name__}")


def gravar_estado(caminho, estado):
    pasta = os.path.dirname(caminho)
    try:
        os.makedirs(pasta, mode=0o700, exist_ok=True)
        os.chmod(pasta, 0o700)
        tmp = caminho + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(estado, f)
        os.replace(tmp, caminho)
    except OSError as e:
        raise ErroAtento(f"não gravou o estado em {caminho}: {type(e).__name__}")
