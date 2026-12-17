"""Edição de mensagem que já tem Resposta e menção a número que não é da Persona."""
import unittest

from auxiliar import AGORA, CFG, ENVIA, MIN, Fake, chegada, decisao_para, msg
from atento.envio import identificador_de_envio
from atento.erros import ErroAtento
from atento.tick import tick

PERSONA = {"persona_tokens": ["5500000000001"]}


def edicao(i, texto="@111 oi, corrigido"):
    return Fake([msg(i, "a1", texto, 2)], chegadas=[chegada(i, "edicao")],
                decisao=decisao_para([(1, "resposta nova")]))


class EdicaoIgnorada(unittest.TestCase):
    def test_resposta_enviada_e_editada_nao_gera_consulta_nem_pedido(self):
        estado = {"vistas": ["m1"], "tentativas": {"m1": 1},
                  "respondidas": {"m1": {"destino": "pedido", "em_ms": AGORA - MIN}},
                  "enviados": {identificador_de_envio(ENVIA, "m1"): AGORA - MIN}}
        f = edicao(1)
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), f.pedidos, relato["edicoes_ignoradas"]), ([], [], 1))
        self.assertEqual([e["id"] for e in f.eventos("edicao_ignorada")], ["m1"])
        self.assertEqual((estado["vistas"], estado["tentativas"]), (["m1"], {"m1": 1}))  # continua vista

    def test_edicao_ignorada_seguida_de_reinicio_do_cursor_nao_semeia_a_mensagem(self):
        estado = {"vistas": ["m1"], "respondidas": {"m1": {"destino": "pedido", "em_ms": AGORA - MIN}},
                  "enviados": {identificador_de_envio(ENVIA, "m1"): AGORA - MIN}}
        tick(ENVIA, estado, edicao(1).bordas(), AGORA)
        estado["cursor"]["em_ms"] = AGORA - 3 * 60 * MIN  # o Cursor envelheceu
        g = edicao(1)
        g.paginas = [{"chegadas": [], "proximo": "m2", "ultima": True}]
        tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertEqual((g.consultas(), g.pedidos), ([], []))

    def test_resposta_descartada_pelo_limite_tambem_ignora_a_edicao(self):
        estado = {"vistas": ["m1"], "respondidas": {"m1": {"destino": "descartada", "em_ms": AGORA - MIN}}}
        f = edicao(1)
        tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), len(f.eventos("edicao_ignorada"))), ([], 1))

    def test_resposta_decidida_sem_pedido_e_trocada_pela_do_texto_novo(self):
        # o reenvio da velha falha no início do Tick; a edição chega pelo Diário e troca a Resposta
        estado = {"vistas": ["m1"], "decididas": {"m1": {"texto": "resposta velha", "em": AGORA - MIN}},
                  "respondidas": {"m1": {"destino": "decidida", "em_ms": AGORA - MIN}}}
        f = edicao(1)
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5"), None]
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)  # o erro do primeiro reenvio ainda é reportado
        self.assertEqual([p[1] for p in f.pedidos], ["resposta velha", "resposta nova"])
        self.assertEqual([p[1] for p in f.envios], ["resposta nova"])
        self.assertEqual([e["id"] for e in f.eventos("resposta_trocada")], ["m1"])

    def test_sem_resposta_a_edicao_volta_a_avaliacao_como_no_dry_run(self):
        estado = {"vistas": ["m1"], "tentativas": {"m1": 1}}
        f = edicao(1)
        tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(len(f.consultas()), 1)
        self.assertEqual(f.envios[0][1], "resposta nova")


class MencaoDesconhecida(unittest.TestCase):
    def cenario(self, texto, **cfg):
        f = Fake([msg(1, "a1", texto, 2)], chegadas=[chegada(1)], decisao={"respostas": [], "silencio": []})
        relato = tick({**CFG, **PERSONA, **cfg}, {}, f.bordas(), AGORA)
        return f, relato

    def test_persona_tokens_errado_gera_o_evento_com_os_numeros(self):
        f, relato = self.cenario("@5500000000002 está aí?")
        e = f.eventos("mencao_desconhecida")
        self.assertEqual([(x["id"], x["numeros"]) for x in e], [("m1", ["5500000000002"])])
        self.assertEqual(relato["mencoes_desconhecidas"], 1)

    def test_persona_tokens_certo_nao_gera(self):
        f, _ = self.cenario("@5500000000001 oi")
        self.assertEqual(f.eventos("mencao_desconhecida"), [])

    def test_duas_mencoes_na_mesma_mensagem_geram_um_evento_com_os_dois_numeros(self):
        f, _ = self.cenario("@5500000000002 e @5500000000003")
        self.assertEqual(len(f.eventos("mencao_desconhecida")), 1)
        self.assertEqual(f.eventos("mencao_desconhecida")[0]["numeros"], ["5500000000002", "5500000000003"])

    def test_gera_mesmo_quando_outro_gatilho_provoca(self):
        f, _ = self.cenario("persona, fala com @5500000000002")
        self.assertEqual(len(f.eventos("mencao_desconhecida")), 1)
        self.assertEqual(len(f.consultas()), 1)

    def test_fala_propria_nao_gera(self):
        f = Fake([msg(1, "p-tel", "@5500000000002 oi", 2)], chegadas=[chegada(1)])
        tick({**CFG, **PERSONA}, {}, f.bordas(), AGORA)
        self.assertEqual(f.eventos("mencao_desconhecida"), [])

    def test_o_evento_nao_muda_o_codigo_de_saida_nem_vai_ao_estado(self):
        f = Fake([msg(1, "a1", "@5500000000002", 2)], chegadas=[chegada(1)])
        estado = {}
        tick({**CFG, **PERSONA}, estado, f.bordas(), AGORA)
        self.assertNotIn("5500000000002", str(estado))


if __name__ == "__main__":
    unittest.main()
