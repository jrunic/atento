import unittest

from auxiliar import CFG, msg
from atento import plano as pl


class Pedido(unittest.TestCase):
    def test_pedido_usa_so_a_configuracao_e_mascara_marcacoes(self):
        msgs = [msg(1, "a1", "oi @111 e @999999", 3), msg(2, None, "falei", 2, direcao="enviada")]
        plano = {"janela": msgs, "cands": [(msgs[0], "marcacao")]}
        p = pl.montar_pedido(CFG, plano, {"a1": "Ana Silva"}, "REGRAS", "CONTEXTO")
        self.assertIn("Você é a Persona no grupo.", p)
        self.assertIn("Ana: oi @Persona e @alguém", p)
        self.assertIn("Persona: falei", p)
        self.assertIn("[1] (marcacao)", p)

    def test_esquema_acompanha_o_teto_de_candidatas(self):
        self.assertEqual(pl.esquema_da_decisao(CFG)["properties"]["respostas"]["maxItems"], 3)
