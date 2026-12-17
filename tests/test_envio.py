"""Núcleo do envio: identificador, vagas, ordem das guardas e retenção."""
import unittest

from auxiliar import AGORA, CFG, MIN
from atento.envio import (UM_DIA_MS, UMA_HORA_MS, decidir_envio, envios_da_ultima_hora, identificador_de_envio,
                          podar, vagas)

GRUPO = {**CFG, "endereco": "grupo@g.us", "max_respostas_hora": 2}


class Identificador(unittest.TestCase):
    def test_e_um_uuid_estavel_para_o_mesmo_grupo_e_a_mesma_mensagem(self):
        a = identificador_de_envio(GRUPO, "m1")
        self.assertEqual(a, identificador_de_envio(GRUPO, "m1"))
        self.assertEqual(len(a), 36)
        self.assertEqual(a.count("-"), 4)

    def test_muda_com_a_mensagem_e_com_o_endereco_mas_nao_com_o_nome_da_configuracao(self):
        base = identificador_de_envio(GRUPO, "m1")
        self.assertNotEqual(base, identificador_de_envio(GRUPO, "m2"))
        self.assertNotEqual(base, identificador_de_envio({**GRUPO, "endereco": "outro@g.us"}, "m1"))
        self.assertEqual(base, identificador_de_envio({**GRUPO, "nome": "renomeado"}, "m1"))


class Limite(unittest.TestCase):
    def test_so_conta_o_que_e_da_ultima_hora(self):
        estado = {"envios_hora": [AGORA - UMA_HORA_MS - 1, AGORA - 10 * MIN]}
        self.assertEqual(envios_da_ultima_hora(estado, AGORA), [AGORA - 10 * MIN])

    def test_vagas_descontam_envios_da_hora_e_respostas_decididas(self):
        self.assertEqual(vagas(GRUPO, {}, AGORA), 2)
        self.assertEqual(vagas(GRUPO, {"envios_hora": [AGORA - MIN]}, AGORA), 1)
        self.assertEqual(vagas(GRUPO, {"envios_hora": [AGORA - MIN], "decididas": {"m1": {}}}, AGORA), 0)

    def test_vagas_nunca_ficam_negativas(self):
        self.assertEqual(vagas(GRUPO, {"decididas": {"m1": {}, "m2": {}, "m3": {}}}, AGORA), 0)


class OrdemDasGuardas(unittest.TestCase):
    def estado_com_envio_pedido(self):
        return {"enviados": {identificador_de_envio(GRUPO, "m1"): AGORA - MIN}}

    def test_sem_nada_a_impedir_envia(self):
        self.assertEqual(decidir_envio(GRUPO, {}, "m1", AGORA, parado=False), "enviar")

    def test_parada_vence_o_limite(self):
        cheio = {"envios_hora": [AGORA - MIN, AGORA - 2 * MIN]}
        self.assertEqual(decidir_envio(GRUPO, cheio, "m1", AGORA, parado=True), "parar")
        self.assertEqual(decidir_envio(GRUPO, cheio, "m1", AGORA, parado=False), "limite")

    def test_ja_pedida_vence_a_parada_e_o_limite(self):
        estado = {**self.estado_com_envio_pedido(), "envios_hora": [AGORA - MIN, AGORA - 2 * MIN]}
        self.assertEqual(decidir_envio(GRUPO, estado, "m1", AGORA, parado=True), "pular")

    def test_ja_pedida_nao_conta_no_limite(self):
        estado = self.estado_com_envio_pedido()
        self.assertEqual(decidir_envio(GRUPO, estado, "m1", AGORA, parado=False), "pular")
        self.assertEqual(envios_da_ultima_hora(estado, AGORA), [])


class Retencao(unittest.TestCase):
    def test_poda_o_que_passou_da_retencao_e_guarda_o_resto(self):
        estado = {"envios_hora": [AGORA - UMA_HORA_MS - 1, AGORA - MIN],
                  "enviados": {"velho": AGORA - UM_DIA_MS - 1, "novo": AGORA - MIN},
                  "respondidas": {"m1": {"destino": "pedido", "em_ms": AGORA - UM_DIA_MS - 1},
                                  "m2": {"destino": "pedido", "em_ms": AGORA - MIN}},
                  "decididas": {"m3": {"texto": "x", "em": AGORA - 30 * MIN}}}
        podar(estado, AGORA)
        self.assertEqual(estado["envios_hora"], [AGORA - MIN])
        self.assertEqual(list(estado["enviados"]), ["novo"])
        self.assertEqual(list(estado["respondidas"]), ["m2"])
        self.assertIn("m3", estado["decididas"])


if __name__ == "__main__":
    unittest.main()
