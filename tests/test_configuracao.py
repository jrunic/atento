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


class ConfiguracaoDoEnvio(unittest.TestCase):
    def grupo(self, extra):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        with open(os.path.join(RAIZ, "exemplos", "grupo.toml")) as f:
            base = f.read()
        caminho = os.path.join(d.name, "grupo.toml")
        with open(caminho, "w") as f:
            f.write(extra + "\n" + base)
        return caminho

    def test_envio_vem_desligado_e_com_teto_de_seis_por_hora(self):
        cfg = cf.carregar_configuracao(os.path.join(RAIZ, "exemplos", "grupo.toml"))
        self.assertEqual((cfg["enviar"], cfg["max_respostas_hora"]), (False, 6))

    def test_enviar_com_texto_aborta_mesmo_que_o_texto_seja_false(self):
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_configuracao(self.grupo('enviar = "false"\nconfiguracao_envio = "conta-x"'))
        self.assertIn("true ou false", str(ctx.exception))  # o tipo errado é o motivo, não a falta da conta

    def test_enviar_ligado_exige_a_configuracao_de_envio(self):
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_configuracao(self.grupo("enviar = true"))
        self.assertIn("configuracao_envio", str(ctx.exception))

    def test_enviar_ligado_com_configuracao_de_envio_carrega(self):
        cfg = cf.carregar_configuracao(self.grupo('enviar = true\nconfiguracao_envio = "conta-x"'))
        self.assertEqual((cfg["enviar"], cfg["configuracao_envio"]), (True, "conta-x"))

    def test_teto_que_nao_e_inteiro_positivo_aborta(self):
        for valor in ('"6"', "0", "-1", "true", "1.5"):
            with self.subTest(valor=valor), self.assertRaises(ErroAtento):
                cf.carregar_configuracao(self.grupo(f"max_respostas_hora = {valor}"))

    def test_grupo_chamado_parar_aborta(self):
        caminho = self.grupo("")
        with open(caminho) as f:
            texto = f.read().replace('nome = "grupo-exemplo"', 'nome = "PARAR"')
        with open(caminho, "w") as f:
            f.write(texto)
        with self.assertRaises(ErroAtento):
            cf.carregar_configuracao(caminho)
