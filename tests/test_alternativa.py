"""A configuração alternativa: o que pode mudar e onde o dia diverge."""
import unittest

from atento.alternativa import conferir_alternativa, diferencas
from atento.erros import ErroAtento
from atento.repeticao import repetir
from auxiliar import CFG, decisao_para
from test_repeticao import FIM, INI, Mundo, m


class Conferir(unittest.TestCase):
    def test_aceita_mudar_o_perfil_e_os_parametros_de_leitura(self):
        alt = {**CFG, "gatilhos": ["marcacao"], "debounce_s": 30, "janela_min": 20, "max_msgs": 10,
               "max_candidatas_por_lote": 1, "max_idade_min": 5, "continuacao_min": 2, "nome_regex": "x",
               "modelo": "outro"}
        conferir_alternativa({**CFG, "modelo": "um"}, alt)

    def test_recusa_outro_grupo_e_diz_a_chave_sem_o_valor(self):
        for chave, valor in (("conversa_id", "c9"), ("endereco", "segredo@g.us"), ("nome", "outro"),
                             ("persona_tokens", ["999"]), ("pasta", "/x"), ("max_chars", 5), ("enviar", True),
                             ("max_respostas_hora", 99)):
            with self.subTest(chave=chave):
                with self.assertRaises(ErroAtento) as c:
                    conferir_alternativa(CFG, {**CFG, chave: valor})
                self.assertIn(chave, str(c.exception))
                self.assertNotIn("segredo", str(c.exception))

    def test_recusa_chave_que_so_a_alternativa_tem(self):
        with self.assertRaises(ErroAtento) as c:
            conferir_alternativa(CFG, {**CFG, "regras": "outras.md"})
        self.assertIn("regras", str(c.exception))

    def test_lista_todas_as_chaves_que_diferem(self):
        with self.assertRaises(ErroAtento) as c:
            conferir_alternativa(CFG, {**CFG, "conversa_id": "c9", "endereco": "x"})
        self.assertIn("conversa_id, endereco", str(c.exception))


class Diferencas(unittest.TestCase):
    def setUp(self):
        self.msgs = [m(1, "a1", "@111 marcou", 10), m(2, "a2", "persona, nome", 60), m(3, "a3", "@111 terceira", 120)]

    def test_candidata_so_da_base_e_gatilho_que_difere(self):
        base = repetir(CFG, self.msgs, INI, FIM, None, com_modelo=False)
        alt = repetir({**CFG, "gatilhos": ["marcacao"]}, self.msgs, INI, FIM, None, com_modelo=False)
        d = diferencas(base, alt)
        self.assertEqual([c["id"] for c in d["so_na_base"]], ["m2"])
        self.assertEqual(d["so_na_alternativa"], [])
        self.assertEqual(d["decisoes_que_diferem"], [])

    def test_candidata_so_da_alternativa(self):
        base = repetir({**CFG, "gatilhos": ["marcacao"]}, self.msgs, INI, FIM, None, com_modelo=False)
        alt = repetir(CFG, self.msgs, INI, FIM, None, com_modelo=False)
        d = diferencas(base, alt)
        self.assertEqual([c["id"] for c in d["so_na_alternativa"]], ["m2"])
        self.assertEqual(d["so_na_base"], [])

    def test_perfil_de_nome_troca_o_gatilho_da_mesma_mensagem(self):
        msgs = [m(1, "a1", "persona @111 oi", 10)]
        base = repetir({**CFG, "gatilhos": ["marcacao", "nome"]}, msgs, INI, FIM, None, com_modelo=False)
        alt = repetir({**CFG, "gatilhos": ["nome"]}, msgs, INI, FIM, None, com_modelo=False)
        (g,) = diferencas(base, alt)["gatilhos_que_diferem"]
        self.assertEqual((g["id"], g["base"], g["alternativa"]), ("m1", "marcacao", "nome"))

    def test_decisoes_que_diferem(self):
        msgs = [m(1, "a1", "@111 um", 10)]
        base = repetir(CFG, msgs, INI, FIM, Mundo(decisao_para([(1, "oi")])).bordas())
        alt = repetir(CFG, msgs, INI, FIM, Mundo({"respostas": [], "silencio": [{"ref": 1, "motivo": "x"}]}).bordas())
        (d,) = diferencas(base, alt)["decisoes_que_diferem"]
        self.assertEqual((d["id"], d["base"], d["alternativa"]), ("m1", "responde", "silencio"))

    def test_o_texto_diferente_da_mesma_decisao_nao_e_divergencia(self):
        msgs = [m(1, "a1", "@111 um", 10)]
        base = repetir(CFG, msgs, INI, FIM, Mundo(decisao_para([(1, "oi")])).bordas())
        alt = repetir(CFG, msgs, INI, FIM, Mundo(decisao_para([(1, "olá, tudo bem?")])).bordas())
        self.assertEqual(diferencas(base, alt)["decisoes_que_diferem"], [])

    def test_dias_iguais_nao_divergem(self):
        base = repetir(CFG, self.msgs, INI, FIM, None, com_modelo=False)
        d = diferencas(base, base)
        self.assertEqual([len(v) for v in d.values()], [0, 0, 0, 0])


if __name__ == "__main__":
    unittest.main()
