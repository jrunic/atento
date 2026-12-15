"""Trilha de Decisões: texto de terceiros, só do usuário, fora do log do job, com retenção."""
import datetime
import json
import os


def registrar_em(arquivo):
    def registrar(evento):
        fd = os.open(arquivo, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(json.dumps({"em": datetime.datetime.now(datetime.timezone.utc).isoformat(), **evento},
                               ensure_ascii=False) + "\n")
    return registrar


def podar_trilha(arquivo, agora, dias=30, limite_bytes=512 * 1024):
    """Tira da Trilha as linhas com mais de `dias`. Só mexe no arquivo quando ele passa de `limite_bytes`;
    devolve quantas linhas saíram."""
    if not os.path.exists(arquivo) or os.path.getsize(arquivo) <= limite_bytes:
        return 0
    corte = agora - datetime.timedelta(days=dias)
    mantidas, total = [], 0
    with open(arquivo) as f:
        for linha in f:
            total += 1
            try:
                em = datetime.datetime.fromisoformat(json.loads(linha)["em"])
            except (ValueError, KeyError):
                continue
            if em >= corte:
                mantidas.append(linha)
    tmp = arquivo + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.writelines(mantidas)
    os.replace(tmp, arquivo)
    return total - len(mantidas)
