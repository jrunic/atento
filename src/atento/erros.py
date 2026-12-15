"""Erros do Atento."""


class ErroAtento(RuntimeError):
    """Falha que faz o Tick sair com código diferente de 0. A mensagem nunca leva texto de mensagem."""


class ErroMarcadorExpirado(ErroAtento):
    """O malote não reconhece mais o marcador do Cursor."""
