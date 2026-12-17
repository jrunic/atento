"""Onde ficam os arquivos da Parada de Emergência e como se lê a existência deles."""
import os
import tempfile
import unittest
from unittest import mock

from auxiliar import CFG
from atento import estado as es


class ArquivosDaParada(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {"ATENTO_HOME": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def test_global_fica_ao_lado_dos_grupos_e_a_do_grupo_dentro_do_estado_dele(self):
        base = os.path.join(self.tmp.name, "estado")
        self.assertEqual(es.arquivo_de_parada_global(), os.path.join(base, "PARAR"))
        self.assertEqual(es.arquivo_de_parada(CFG), os.path.join(base, "grupo-teste", "PARAR"))

    def test_sem_atento_home_usa_o_xdg_sem_agrupador(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/xdg"}), mock.patch.dict(os.environ, clear=False):
            os.environ.pop("ATENTO_HOME")
            self.assertEqual(es.arquivo_de_parada_global(), "/xdg/atento/PARAR")
            self.assertEqual(es.arquivo_de_parada(CFG), "/xdg/atento/grupo-teste/PARAR")

    def test_ausente_nao_e_parada(self):
        self.assertFalse(es.parada_presente(es.arquivo_de_parada_global()))

    def test_presente_e_parada(self):
        caminho = es.arquivo_de_parada_global()
        os.makedirs(os.path.dirname(caminho))
        open(caminho, "w").close()
        self.assertTrue(es.parada_presente(caminho))

    def test_erro_que_nao_e_inexistencia_conta_como_parada(self):
        arquivo = os.path.join(self.tmp.name, "arquivo")
        open(arquivo, "w").close()
        self.assertTrue(es.parada_presente(os.path.join(arquivo, "PARAR")))  # o pai não é diretório
        pasta = os.path.join(self.tmp.name, "fechada")
        os.mkdir(pasta)
        os.chmod(pasta, 0)
        self.addCleanup(os.chmod, pasta, 0o700)
        if os.access(pasta, os.R_OK | os.X_OK):
            self.skipTest("o usuário ignora permissão de pasta")
        self.assertTrue(es.parada_presente(os.path.join(pasta, "PARAR")))


if __name__ == "__main__":
    unittest.main()
