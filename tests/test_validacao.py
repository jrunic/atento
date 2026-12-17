import unittest

from auxiliar import CFG, msg
from atento import plano as pl
from atento.erros import ErroAtento


class Validacao(unittest.TestCase):
    def setUp(self):
        self.msgs = [msg(1, "a1", "x", 5), msg(2, "a1", "@111 oi", 4)]
        self.plano = {"janela": self.msgs, "cands": [(self.msgs[1], "marcacao")]}

    def v(self, respostas, silencio=None):
        return pl.validar(CFG, self.plano, {"respostas": respostas, "silencio": silencio or []})

    def r(self, ref, texto):
        return {"ref": ref, "texto": texto, "base": "conversa", "motivo": "x"}

    def test_aceita_resposta_valida(self):
        ok, rec = self.v([self.r(2, "ok")])
        self.assertEqual(([(m["id"], t) for m, t in ok], rec), ([("m2", "ok")], []))

    def test_recusas(self):
        casos = {"ref fora das candidatas": self.r(1, "ok"), "texto vazio ou longo demais": self.r(2, "  "),
                 "parece CPF": self.r(2, "meu cpf 123.456.789-09")}
        for motivo, resposta in casos.items():
            ok, rec = self.v([resposta])
            self.assertEqual((ok, rec[0][1]), ([], motivo))
        ok, rec = self.v([self.r(2, "a" * 701)])
        self.assertEqual(rec[0][1], "texto vazio ou longo demais")
        ok, rec = self.v([self.r(9, "ok")])
        self.assertEqual(rec[0][1], "ref fora das candidatas")

    def test_texto_que_comeca_com_dois_hifens_e_recusado_mas_lista_com_um_hifen_passa(self):
        ok, rec = self.v([self.r(2, "--oi")])
        self.assertEqual((ok, rec[0][1]), ([], "texto começa com --"))
        ok, rec = self.v([self.r(2, "- um item")])
        self.assertEqual((len(ok), rec), (1, []))

    def test_ref_repetida(self):
        ok, rec = self.v([self.r(2, "a"), self.r(2, "b")])
        self.assertEqual((len(ok), rec[0][1]), (1, "ref repetida"))

    def test_ref_de_silencio_fora_das_candidatas(self):
        for ref in (1, 7):  # 1 está na janela mas não é candidata; 7 nem na janela está
            ok, rec = self.v([], [{"ref": ref, "motivo": "x"}])
            self.assertEqual(rec[0][1], "ref de silêncio fora das candidatas")
        ok, rec = self.v([], [{"ref": 2, "motivo": "x"}])
        self.assertEqual(rec, [])

    def test_decisao_fora_do_esquema_levanta(self):
        with self.assertRaises(ErroAtento):
            pl.validar(CFG, self.plano, {"respostas": "x"})
