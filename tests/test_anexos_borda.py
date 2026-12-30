"""A borda real (`Reais`) dos anexos, com o paseo falso: a marca, o arquivamento que diz se recolheu tudo e o pedido grande."""
import os
import tempfile
import unittest

from auxiliar import MIN, msg
from atento import bordas as b
from atento import configuracao as cf
from atento.erros import ErroAtento

BIN = os.path.join(os.path.dirname(__file__), "fixtures", "bin")


class Borda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pasta = os.path.join(self.tmp.name, "pasta")
        os.makedirs(self.pasta)
        self.salvos = {k: os.environ.get(k) for k in os.environ}
        os.environ.update(ATENTO_HOME=self.tmp.name, STUB_LOG=os.path.join(self.tmp.name, "log"),
                          PATH=BIN + os.pathsep + os.environ["PATH"])
        self.addCleanup(self.restaura)
        self.cfg = {**cf.PADROES, "nome": "g", "pasta": self.pasta, "conversa_id": "c1", "anexos": ["imagem"]}

    def restaura(self):
        for k in [k for k in os.environ if k not in self.salvos]:
            os.environ.pop(k)
        os.environ.update({k: v for k, v in self.salvos.items()})

    def reais(self):
        return b.Reais(self.cfg, {}, b.Prazo(200), 0)

    def marca(self):
        return os.path.join(self.pasta, b.MARCA_DE_ANEXOS)

    def test_arquivar_diz_se_recolheu_tudo(self):
        self.assertTrue(self.reais().arquivar())
        os.environ["STUB_ARCHIVE_RC"] = "1"
        self.assertFalse(self.reais().arquivar())   # o Paseo recusou arquivar um agente
        os.environ.pop("STUB_ARCHIVE_RC")
        os.environ["STUB_LS_RC"] = "1"
        self.assertFalse(self.reais().arquivar())   # nem a lista dos agentes veio

    def test_limpar_apaga_a_marca_e_os_arquivos_mas_mantem_a_marca_quando_pedido(self):
        anexos = os.path.join(self.tmp.name, "estado", "g", "anexos")
        os.makedirs(anexos)
        for manter in (False, True):
            with open(self.marca(), "w"), open(os.path.join(anexos, "anexo-1.png"), "w"):
                pass
            self.reais().limpar_anexos(manter_marca=manter)
            self.assertEqual(os.path.exists(self.marca()), manter)
            self.assertEqual(os.listdir(anexos), [])
            if manter:
                os.unlink(self.marca())

    def test_marca_que_nao_grava_levanta_para_a_consulta_seguir_sem_arquivos(self):
        os.chmod(self.pasta, 0o500)
        self.addCleanup(os.chmod, self.pasta, 0o700)
        origem = os.path.join(self.tmp.name, "o.png")
        import arquivos_de_prova as ap
        with open(origem, "wb") as f:
            f.write(ap.png(10, 10))
        os.environ["STUB_MIDIA_ARQUIVO"] = origem
        m = {**msg(1, "a1", "", 3), "anexos": [{"id": "x1", "tipo": "image", "presenca": "presente", "tamanho": 100}]}
        p = msg(2, "a1", "@111 olha", 2)
        with self.assertRaises(ErroAtento) as e:
            self.reais().anexos({"cands": [(p, "marcacao")], "janela": [m, p]}, [m, p])
        self.assertIn("marca", str(e.exception))

    def test_argumento_longo_demais_vira_erro_do_atento_e_nao_oserror(self):
        r = self.reais()
        with self.assertRaises(ErroAtento) as e:
            r._rodar(["paseo", "run", "x" * 300000], 5)
        self.assertIn("não rodou (OSError)", str(e.exception))
        with self.assertRaises(ErroAtento):
            r._rodar(["paseo", "run", "byte nulo \0 no pedido"], 5)


if __name__ == "__main__":
    unittest.main()
