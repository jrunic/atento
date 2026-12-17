"""Limite Total: o contador compartilhado entre os Grupos, com trava de arquivo (Unix).

O contador guarda só os instantes dos Envios cujo pedido o malote aceitou, de todos os Grupos, na última hora.
A trava é um arquivo à parte (a gravação do contador troca o arquivo, e a trava ficaria num arquivo que já não existe).
Verificar o teto, pedir o Envio e registrar acontecem sob a trava.
"""
import contextlib
import fcntl
import json
import os
import time

from .envio import UMA_HORA_MS
from .erros import ErroAtento

NOME_DO_CONTADOR = ".limite-total.json"
NOME_DA_TRAVA = ".limite-total.trava"
PAUSA_S = 0.05


class LimiteTotal:
    def __init__(self, base, teto, restante=lambda: 10.0):
        """`base` é a pasta de estado do Atento; `restante` diz quantos segundos sobram do prazo do Grupo, e a espera
        pela trava não passa disso."""
        self.base, self.teto, self.restante = base, teto, restante
        self.contador = os.path.join(base, NOME_DO_CONTADOR)
        self.arquivo_da_trava = os.path.join(base, NOME_DA_TRAVA)

    def _instantes(self, agora_ms):
        if not os.path.exists(self.contador):
            return []
        try:
            with open(self.contador) as f:
                lidos = json.load(f)
            if not isinstance(lidos, list) or any(isinstance(x, bool) or not isinstance(x, int) for x in lidos):
                raise ValueError("forma")
        except (OSError, ValueError) as e:
            raise ErroAtento(f"contador do Limite Total ilegível em {self.contador}: {type(e).__name__}")
        return [t for t in lidos if agora_ms - t < UMA_HORA_MS]

    def vagas(self, agora_ms):
        return max(0, self.teto - len(self._instantes(agora_ms)))

    def cheio(self, agora_ms):
        return self.vagas(agora_ms) == 0

    def registrar(self, agora_ms):
        """Um Envio aceito. Só se chama sob a trava."""
        instantes = self._instantes(agora_ms) + [agora_ms]
        try:
            os.makedirs(self.base, mode=0o700, exist_ok=True)
            tmp = self.contador + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(instantes, f)
            os.replace(tmp, self.contador)
        except OSError as e:
            raise ErroAtento(f"não gravou o contador do Limite Total: {type(e).__name__}")

    @contextlib.contextmanager
    def trava(self):
        """Trava exclusiva do contador. A espera conta no prazo do Grupo; esgotado, levanta ErroAtento."""
        try:
            os.makedirs(self.base, mode=0o700, exist_ok=True)
            fd = os.open(self.arquivo_da_trava, os.O_WRONLY | os.O_CREAT, 0o600)
        except OSError as e:
            raise ErroAtento(f"não abriu a trava do Limite Total: {type(e).__name__}")
        try:
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if self.restante() <= PAUSA_S:
                        raise ErroAtento("trava do Limite Total ocupada até o fim do prazo do Grupo")
                    time.sleep(PAUSA_S)
            yield
        finally:
            os.close(fd)
