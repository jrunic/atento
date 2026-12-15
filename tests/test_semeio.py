"""Reinício do Cursor: o que chegou no intervalo parado e ainda não passou da idade máxima não se perde."""
import unittest

from auxiliar import AGORA, CFG, MIN, Fake, chegada, decisao_para, msg
from atento.erros import ErroAtento
from atento.tick import tick

PARADO = {"cursor": {"marcador": "antigo", "em_ms": AGORA - 21 * MIN}}


class Semeio(unittest.TestCase):
    def test_cursor_parado_avalia_a_marcacao_feita_durante_o_intervalo(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, dict(PARADO), f.bordas(), AGORA)
        self.assertEqual((relato["reiniciou"], relato["semeadas"], relato["candidatas"], relato["respostas"]),
                         (True, 1, 1, 1))

    def test_o_primeiro_tick_tambem_semeia(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((relato["reiniciou"], relato["semeadas"], relato["candidatas"]), (False, 1, 1))

    def test_marcador_expirado_semeia(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[], expirado_na_primeira=True,
                 decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, {"cursor": {"marcador": "velho", "em_ms": AGORA}}, f.bordas(), AGORA)
        self.assertEqual((relato["reiniciou"], relato["semeadas"], relato["respostas"]), (True, 1, 1))

    def test_so_semeia_o_que_e_mais_novo_que_a_idade_maxima(self):
        f = Fake([msg(1, "a1", "@111 velha", 30), msg(2, "a1", "@111 nova", 2)], chegadas=[],
                 decisao=decisao_para([(2, "ok")]))
        estado = dict(PARADO)
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["semeadas"], relato["candidatas"]), (1, 1))
        self.assertEqual(f.eventos("descartada"), [])

    def test_nao_semeia_o_que_ja_foi_visto(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[])
        estado = {**PARADO, "vistas": ["m1"]}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["semeadas"], relato["candidatas"], f.consultas()), (0, 0, []))

    def test_semeio_nao_duplica_o_que_o_diario_ja_trouxe(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[chegada(1)], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((relato["semeadas"], relato["candidatas"]), (0, 1))

    def test_falha_da_janela_no_reinicio_nao_grava_o_cursor_e_o_proximo_tick_semeia_de_novo(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[], decisao=decisao_para([(1, "ok")]))
        b = f.bordas()
        b.janela = lambda desde: (_ for _ in ()).throw(ErroAtento("malote mensagens saiu 5"))
        estado = dict(PARADO)
        with self.assertRaises(ErroAtento):
            tick(CFG, estado, b, AGORA)
        self.assertEqual(estado["cursor"]["marcador"], "antigo")  # o Cursor não andou sem semear
        f2 = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, estado, f2.bordas(), AGORA + MIN)
        self.assertEqual(relato["respostas"], 1)

    def test_agendador_com_intervalo_maior_que_a_idade_maxima_ainda_avalia(self):
        estado = {}
        tick(CFG, estado, Fake([], chegadas=[]).bordas(), AGORA - 21 * MIN)
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[chegada(1)], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["reiniciou"], relato["respostas"]), (True, 1))
