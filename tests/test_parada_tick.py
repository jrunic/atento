"""A Parada de Emergência no Tick: no início, antes da consulta ao modelo, e a retomada."""
import unittest

from auxiliar import AGORA, CFG, MIN, Fake, chegada, decisao_para, msg
from atento.tick import tick


def cenario(**kw):
    return Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[chegada(1)], decisao=decisao_para([(1, "olá")]), **kw)


class ParadaNoInicio(unittest.TestCase):
    def test_nao_le_o_diario_nao_consulta_e_nao_mexe_no_cursor(self):
        f = cenario()
        f.parada = True
        estado = {}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertTrue(relato["parado"])
        self.assertEqual((f.marcadores_lidos, f.consultas(), f.janelas()), ([], [], []))
        self.assertNotIn("verificar", f.chamadas)
        self.assertNotIn("cursor", estado)
        self.assertEqual(estado["parado_em"], AGORA)
        self.assertEqual(f.gravacoes[-1]["parado_em"], AGORA)

    def test_recolhe_o_agente_do_modelo_que_sobrou(self):
        f = cenario()
        f.parada = True
        tick(CFG, {}, f.bordas(), AGORA)
        self.assertIn("arquivar", f.chamadas)

    def test_falha_ao_recolher_agente_nao_derruba_o_tick_parado(self):
        from atento.erros import ErroAtento
        f = cenario()
        f.parada = True
        bordas = f.bordas()
        bordas.arquivar = lambda: (_ for _ in ()).throw(ErroAtento("paseo fora"))
        self.assertTrue(tick(CFG, {}, bordas, AGORA)["parado"])


class ParadaAntesDaConsulta(unittest.TestCase):
    def test_parada_que_chega_depois_do_inicio_impede_a_consulta(self):
        f = cenario()
        f.sequencia_de_paradas = [False, True]  # início livre, antes da consulta parada
        estado = {}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertTrue(relato["parado"])
        self.assertEqual(f.consultas(), [])
        self.assertIn("parado_em", estado)
        self.assertEqual(estado["a_avaliar"], ["m1"])  # nada se perdeu: a retomada decide o que fazer


class Retomada(unittest.TestCase):
    def test_o_que_chegou_antes_da_retomada_nao_e_avaliado(self):
        f = cenario()
        estado = {"parado_em": AGORA - 10 * MIN, "cursor": {"marcador": "m0", "em_ms": AGORA - 10 * MIN}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["retomada"], relato["candidatas"], f.consultas()), (1, 0, []))
        self.assertEqual([(e["id"], e["motivo"]) for e in f.eventos("descartada")], [("m1", "retomada da parada")])
        self.assertNotIn("parado_em", estado)
        self.assertEqual((estado["a_avaliar"], estado["vistas"]), ([], ["m1"]))
        self.assertEqual(estado["cursor"]["em_ms"], AGORA)  # o Cursor anda: a leitura foi feita

    def test_vale_depois_de_semear_o_reinicio_do_cursor(self):
        msgs = [msg(1, "a1", "@111 durante a parada", 5)]
        f = Fake(msgs, chegadas=[], decisao=decisao_para([(1, "olá")]))
        estado = {"parado_em": AGORA - 3 * 60 * MIN, "cursor": {"marcador": "m0", "em_ms": AGORA - 3 * 60 * MIN}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["reiniciou"], relato["semeadas"], relato["retomada"]), (True, 1, 1))
        self.assertEqual(f.consultas(), [])

    def test_o_tick_seguinte_avalia_o_que_chegou_depois_da_retomada(self):
        f = cenario()
        estado = {"parado_em": AGORA - 10 * MIN, "cursor": {"marcador": "m0", "em_ms": AGORA - 10 * MIN}}
        tick(CFG, estado, f.bordas(), AGORA)
        msgs2 = [msg(1, "a1", "@111 oi", 2), msg(2, "a1", "@111 e agora?", 1)]
        g = Fake(msgs2, chegadas=[chegada(2)], decisao=decisao_para([(2, "sim")]))
        relato = tick(CFG, estado, g.bordas(), AGORA + MIN)
        self.assertEqual((relato["candidatas"], relato["respostas"]), (1, 1))

    def test_sem_parada_anterior_nada_muda(self):
        f = cenario()
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((relato["retomada"], relato["respostas"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
