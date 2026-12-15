import os
import tempfile
import unittest

from atento import estado as es
from atento.erros import ErroAtento


class EstadoFalhas(unittest.TestCase):
    def test_nao_conseguir_gravar_vira_erro_claro_e_nao_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            ocupado = os.path.join(d, "arquivo")
            open(ocupado, "w").close()
            with self.assertRaises(ErroAtento) as ctx:
                es.gravar_estado(os.path.join(ocupado, "estado.json"), {})  # o "diretório" é um arquivo
            self.assertIn("não gravou o estado", str(ctx.exception))
