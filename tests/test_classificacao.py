import unittest

from auxiliar import CFG, msg
from atento import classificacao as cl


class Classificacao(unittest.TestCase):
    def test_marcacao_citacao_nome_continuacao_e_nada(self):
        msgs = [msg(1, "a1", "oi @111 tudo bem?", 10),
                msg(2, "a1", "resposta", 9, citacao={"autorId": "p-tel"}),
                msg(3, "a2", "a persona sabe?", 8),
                msg(4, "a2", "bom dia", 7),
                msg(5, None, "falei", 6, direcao="enviada"),
                msg(6, "a2", "e o prazo?", 5)]
        tipos = [cl.tipo_de_provocacao(CFG, msgs, i) for i in range(len(msgs))]
        self.assertEqual(tipos, ["marcacao", "citacao", "nome", None, None, "continuacao"])

    def test_citacao_de_fala_propria_por_direcao(self):
        msgs = [msg(1, "a1", "isso mesmo", 3, citacao={"direcao": "enviada"})]
        self.assertEqual(cl.tipo_de_provocacao(CFG, msgs, 0), "citacao")

    def test_continuacao_fora_do_limite_nao_provoca(self):
        msgs = [msg(1, "a2", "pergunta", 30), msg(2, None, "falei", 29, direcao="enviada"),
                msg(3, "a2", "mais uma", 10)]
        self.assertIsNone(cl.tipo_de_provocacao(CFG, msgs, 2))

    def test_terceira_pessoa_sem_nome_nao_provoca(self):
        msgs = [msg(1, "a1", "o grupo está animado", 3)]
        self.assertIsNone(cl.tipo_de_provocacao(CFG, msgs, 0))

    def test_fala_propria_antes_devolve_interlocutor(self):
        msgs = [msg(1, "a2", "x", 9), msg(2, None, "y", 8, direcao="enviada"),
                msg(3, None, "z", 7, direcao="enviada"), msg(4, "a2", "w", 6)]
        ultima, inter = cl.fala_propria_antes(CFG, msgs, 3)
        self.assertEqual((ultima, inter), (msgs[2]["ocorridaEm"], "a2"))
        self.assertEqual(cl.fala_propria_antes(CFG, msgs, 0), (None, None))


class MencaoDesconhecida(unittest.TestCase):
    def test_numero_fora_de_persona_tokens_e_desconhecido(self):
        from atento.classificacao import mencoes_desconhecidas
        cfg = {**CFG, "persona_tokens": ["5500000000001"]}
        self.assertEqual(mencoes_desconhecidas(cfg, "oi @5500000000002 tudo bem?"), ["5500000000002"])

    def test_numero_da_persona_nao_e_desconhecido(self):
        from atento.classificacao import mencoes_desconhecidas
        cfg = {**CFG, "persona_tokens": ["5500000000001"]}
        self.assertEqual(mencoes_desconhecidas(cfg, "@5500000000001 oi"), [])

    def test_dois_numeros_saem_na_ordem_e_sem_repetir(self):
        from atento.classificacao import mencoes_desconhecidas
        texto = "@5500000000002 e @5500000000003 e de novo @5500000000002"
        self.assertEqual(mencoes_desconhecidas(CFG, texto), ["5500000000002", "5500000000003"])

    def test_menos_de_seis_digitos_nao_e_mencao(self):
        from atento.classificacao import mencoes_desconhecidas
        self.assertEqual(mencoes_desconhecidas(CFG, "@123 @45678"), [])

    def test_texto_vazio_ou_ausente(self):
        from atento.classificacao import mencoes_desconhecidas
        self.assertEqual((mencoes_desconhecidas(CFG, None), mencoes_desconhecidas(CFG, "")), ([], []))
