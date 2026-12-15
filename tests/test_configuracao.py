import os
import tempfile
import unittest

from atento import configuracao as cf
from atento import estado as es
from atento.erros import ErroAtento

RAIZ = os.path.join(os.path.dirname(__file__), "..")


class Configuracao(unittest.TestCase):
    def test_exemplo_carrega_com_os_padroes_por_baixo(self):
        cfg = cf.carregar_configuracao(os.path.join(RAIZ, "exemplos", "grupo.toml"))
        self.assertEqual((cfg["persona_nome"], cfg["debounce_s"], cfg["prazo_total_s"], cfg["retencao_trilha_dias"]),
                         ("Persona", 45, 100, 30))
        self.assertEqual(cfg["ambiente"], {"EXEMPLO_SEM_FERRAMENTAS": "1"})

    def test_campo_obrigatorio_faltando_levanta_dizendo_qual(self):
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "grupo.toml")
            with open(caminho, "w") as f:
                f.write('nome = "x"\n')
            with self.assertRaises(ErroAtento) as ctx:
                cf.carregar_configuracao(caminho)
            self.assertIn("conversa_id", str(ctx.exception))
            self.assertIn("modelo", str(ctx.exception))

    def test_configuracao_ilegivel_levanta(self):
        with self.assertRaises(ErroAtento):
            cf.carregar_configuracao("/nao/existe.toml")

    def test_diretorio_de_configuracao_e_de_estado_seguem_a_variavel_unica(self):
        antigo = os.environ.get("ATENTO_HOME")
        os.environ["ATENTO_HOME"] = "/tmp/base-x"
        try:
            self.assertEqual(cf.diretorio_de_configuracao(), "/tmp/base-x/configuracao")
            self.assertEqual(es.diretorio_de_estado({"nome": "g"}), "/tmp/base-x/estado/g")
        finally:
            if antigo is None:
                del os.environ["ATENTO_HOME"]
            else:
                os.environ["ATENTO_HOME"] = antigo

    def test_diretorio_com_um_grupo_so(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ErroAtento):
                cf.carregar_do_diretorio(d)
            exemplo = open(os.path.join(RAIZ, "exemplos", "grupo.toml")).read()
            for nome in ("a.toml", "b.toml"):
                with open(os.path.join(d, nome), "w") as f:
                    f.write(exemplo)
            with self.assertRaises(ErroAtento) as ctx:
                cf.carregar_do_diretorio(d)
            self.assertIn("um Grupo por diretório", str(ctx.exception))
            os.remove(os.path.join(d, "b.toml"))
            self.assertEqual(cf.carregar_do_diretorio(d)["nome"], "grupo-exemplo")
