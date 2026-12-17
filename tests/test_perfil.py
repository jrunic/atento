"""Perfil de Disparo: só os Gatilhos ligados classificam, e a precedência entre os ligados é a de sempre."""
import unittest

from atento.classificacao import mencoes_desconhecidas, tipo_de_provocacao
from atento.plano import planejar
from auxiliar import AGORA, CFG, msg


def com(*gatilhos):
    return {**CFG, "gatilhos": list(gatilhos)}


PROPRIA = {"p-tel"}


class PerfilDeDisparo(unittest.TestCase):
    def tipo(self, cfg, mensagens, i=-1):
        return tipo_de_provocacao(cfg, mensagens, i if i >= 0 else len(mensagens) - 1)

    def test_sem_a_chave_valem_os_quatro(self):
        self.assertNotIn("gatilhos", CFG)
        self.assertEqual(self.tipo(CFG, [msg(1, "a1", "@111 oi", 2)]), "marcacao")
        self.assertEqual(self.tipo(CFG, [msg(1, "a1", "oi persona", 2)]), "nome")

    def test_gatilho_desligado_nao_classifica(self):
        marcacao = [msg(1, "a1", "@111 oi", 2)]
        nome = [msg(1, "a1", "oi persona", 2)]
        citacao = [msg(1, "a1", "oi", 2, citacao={"autorId": "p-tel"})]
        continuacao = [msg(1, "a2", "como é?", 4), msg(2, "p-tel", "é assim", 3), msg(3, "a2", "e depois?", 2)]
        casos = [("marcacao", marcacao), ("nome", nome), ("citacao", citacao), ("continuacao", continuacao)]
        for ligado, mensagens in casos:
            for outro, _ in casos:
                esperado = ligado if outro == ligado else None
                with self.subTest(ligado=ligado, perfil=outro):
                    self.assertEqual(self.tipo(com(outro), mensagens), esperado)

    def test_precedencia_entre_os_ligados_continua(self):
        texto = [msg(1, "a1", "@111 persona", 2, citacao={"autorId": "p-tel"})]
        self.assertEqual(self.tipo(com("nome", "citacao", "marcacao"), texto), "marcacao")
        self.assertEqual(self.tipo(com("nome", "citacao"), texto), "citacao")
        self.assertEqual(self.tipo(com("nome"), texto), "nome")

    def test_a_mesma_conversa_com_dois_perfis_da_candidatas_diferentes(self):
        mensagens = [msg(1, "a1", "oi persona, tudo bem?", 2)]
        a, b = com("nome"), com("marcacao")
        self.assertEqual(len(planejar(a, mensagens, {}, AGORA)["cands"]), 1)
        self.assertEqual(planejar(b, mensagens, {}, AGORA)["cands"], [])

    def test_mencao_desconhecida_nao_depende_do_perfil(self):
        self.assertEqual(mencoes_desconhecidas(com("nome"), "oi @5500000000009"), ["5500000000009"])
        self.assertEqual(mencoes_desconhecidas(com("marcacao"), "oi @5500000000009"), ["5500000000009"])
