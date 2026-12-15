"""A leitura em duas partes: o Diário diz o que chegou, a janela dá o contexto."""
import unittest

from auxiliar import AGORA, CFG, MIN, Fake, chegada, decisao_para, msg
from atento.erros import ErroAtento
from atento.tick import MAX_PAGINAS, tick


class Diario(unittest.TestCase):
    def test_sem_chegada_nao_le_a_janela_nem_chama_o_modelo(self):
        f = Fake([msg(1, "a1", "@111 oi", 2)], chegadas=[])
        estado = {"cursor": {"marcador": "m0", "em_ms": AGORA - MIN}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((f.janelas(), f.consultas(), f.marcadores_lidos), ([], [], ["m0"]))
        self.assertEqual(relato["candidatas"], 0)

    def test_cursor_anda_e_o_instante_atualiza_ate_na_leitura_vazia(self):
        f = Fake([], chegadas=[])
        estado = {"cursor": {"marcador": "m0", "em_ms": AGORA - 19 * MIN}}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(estado["cursor"], {"marcador": "m1", "em_ms": AGORA})
        self.assertEqual(estado["ultimo_tick_ok_ms"], AGORA)

    def test_grupo_calado_alem_da_idade_maxima_nao_reinicia_enquanto_o_cursor_e_renovado(self):
        estado = {}
        for minutos in (0, 15, 30, 45, 60):  # cada leitura vazia renova o instante do Cursor
            relato = tick(CFG, estado, Fake([], chegadas=[]).bordas(), AGORA + minutos * MIN)
            self.assertFalse(relato["reiniciou"])
        self.assertEqual(estado["cursor"]["em_ms"], AGORA + 60 * MIN)

    def test_mensagem_imatura_fica_a_avaliar_e_entra_no_tick_seguinte(self):
        mensagens = [msg(1, "a1", "@111 oi", 0.5)]
        f = Fake(mensagens, chegadas=[chegada(1)], decisao=decisao_para([(1, "ok")]))
        estado = {}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((estado["a_avaliar"], f.consultas()), (["m1"], []))
        f2 = Fake(mensagens, chegadas=[], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, estado, f2.bordas(), AGORA + MIN)
        self.assertEqual((relato["respostas"], estado["a_avaliar"]), (1, []))

    def test_edicao_devolve_a_mensagem_ja_vista_a_avaliacao(self):
        f = Fake([msg(1, "a1", "@111 agora sim", 2)], chegadas=[chegada(1, "edicao")],
                 decisao=decisao_para([(1, "ok")]))
        estado = {"vistas": ["m1"], "tentativas": {"m1": 2}, "cursor": {"marcador": "m0", "em_ms": AGORA}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["candidatas"], estado["tentativas"]), (1, {"m1": 1}))

    def test_segunda_tentativa_e_no_tick_seguinte_e_a_terceira_nao_existe(self):
        mensagens = [msg(1, "a1", "@111 oi", 2)]
        estado = {}
        for n in (1, 2):
            f = Fake(mensagens, chegadas=[chegada(1)] if n == 1 else [], decisao=ErroAtento("falhou"))
            with self.assertRaises(ErroAtento):
                tick(CFG, estado, f.bordas(), AGORA + n * 100)
            self.assertEqual(len(f.consultas()), 1)  # no máximo uma consulta por Tick
        f = Fake(mensagens, chegadas=[], decisao=decisao_para([(1, "ok")]))
        relato = tick(CFG, estado, f.bordas(), AGORA + 300)
        self.assertEqual((f.consultas(), relato["descartadas"][0]["motivo"]), ([], "tentativas esgotadas"))

    def test_marcador_expirado_reinicia_com_registro_e_nao_falha(self):
        f = Fake([], chegadas=[], expirado_na_primeira=True)
        estado = {"cursor": {"marcador": "velho", "em_ms": AGORA}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertTrue(relato["reiniciou"])
        self.assertEqual(f.eventos("cursor_reiniciado")[0]["motivo"], "marcador expirado")
        self.assertEqual(estado["cursor"]["marcador"], "m0")

    def test_diario_com_varias_paginas_e_lido_ate_o_fim(self):
        paginas = [{"chegadas": [chegada(1)], "proximo": "p1", "ultima": False},
                   {"chegadas": [chegada(2)], "proximo": "p2", "ultima": True}]
        f = Fake([msg(1, "a1", "x", 2), msg(2, "a1", "y", 2)], paginas=paginas)
        estado = {}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(f.marcadores_lidos, ["m0", "p1"])
        self.assertEqual(estado["cursor"]["marcador"], "p2")

    def test_diario_que_nao_chega_ao_fim_aborta_sem_avancar_o_cursor(self):
        sem_fim = [{"chegadas": [], "proximo": "p", "ultima": False}]
        f = Fake([], paginas=sem_fim)
        estado = {"cursor": {"marcador": "m0", "em_ms": AGORA}}
        with self.assertRaises(ErroAtento) as ctx:
            tick(CFG, estado, f.bordas(), AGORA)
        self.assertIn("não chegou ao fim", str(ctx.exception))
        self.assertEqual((len(f.marcadores_lidos), estado["cursor"]["marcador"]), (MAX_PAGINAS, "m0"))

    def test_chegada_de_outro_tipo_e_ignorada(self):
        f = Fake([], chegadas=[{"tipo": "etiqueta", "mensagemId": None}, {"tipo": "anexo-disponivel", "mensagemId": "m9"},
                               {"tipo": "mensagem", "mensagemId": None}])
        estado = {}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(estado["a_avaliar"], [])
