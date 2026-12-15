import os
import tempfile
import unittest

from atento import estado as es
from atento.erros import ErroAtento


class Estado(unittest.TestCase):
    def test_ida_e_volta(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "sub", "estado.json")
            self.assertEqual(es.carregar_estado(caminho), {})
            es.gravar_estado(caminho, {"a": 1})
            self.assertEqual(es.carregar_estado(caminho), {"a": 1})

    def test_estado_e_diretorio_so_do_usuario(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "grupo", "estado.json")
            es.gravar_estado(caminho, {"decididas": {"m1": "texto"}})
            self.assertEqual(os.stat(caminho).st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(os.path.dirname(caminho)).st_mode & 0o777, 0o700)

    def test_diretorio_que_ja_existia_aberto_vira_so_do_usuario(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = os.path.join(d, "grupo")
            os.mkdir(pasta, 0o755)
            es.gravar_estado(os.path.join(pasta, "estado.json"), {})
            self.assertEqual(os.stat(pasta).st_mode & 0o777, 0o700)

    def test_estado_ilegivel_levanta(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "estado.json")
            with open(caminho, "w") as f:
                f.write("{quebrado")
            with self.assertRaises(ErroAtento):
                es.carregar_estado(caminho)
