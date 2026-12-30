"""Anexo que o malote ainda não baixou: a Candidata espera até `anexo_espera_s` (contado da mensagem do anexo)."""
import unittest

from auxiliar import AGORA, CFG, MIN, msg
from atento import plano as pl

CFGA = {**CFG, "anexos": ["imagem", "pdf"], "anexo_espera_s": 90, "anexos_janela_s": 300, "debounce_s": 10}


def com(m, presenca, tipo="image", i=1):
    return {**m, "anexos": [{"id": f"x{i}", "tipo": tipo, "presenca": presenca, "tamanho": 10}]}


def planejar(cfg, msgs, a_avaliar=None):
    estado = {"a_avaliar": a_avaliar if a_avaliar is not None else [m["id"] for m in msgs]}
    return pl.planejar(cfg, msgs, estado, AGORA)


class Espera(unittest.TestCase):
    def test_anexo_pendente_dentro_do_prazo_segura_a_candidata_e_ela_segue_a_avaliar(self):
        m = com(msg(1, "a1", "@111 olha", 0.5), "nunca-obtido")  # 30 s atrás, espera de 90 s
        p = planejar(CFGA, [m])
        self.assertEqual((p["cands"], p["novas"], p["descartadas"]), ([], [], []))

    def test_vencido_o_prazo_a_candidata_vai_ao_modelo(self):
        m = com(msg(1, "a1", "@111 olha", 2), "nunca-obtido")  # 120 s atrás
        self.assertEqual([x["id"] for x, _ in planejar(CFGA, [m])["cands"]], ["m1"])

    def test_imagem_anterior_da_mesma_pessoa_pendente_tambem_segura_a_pergunta(self):
        img = com(msg(1, "a1", "[foto]", 0.8), "nunca-obtido")
        pergunta = msg(2, "a1", "@111 e isso?", 0.7)
        self.assertEqual(planejar(CFGA, [img, pergunta])["cands"], [])
        outra = msg(3, "a2", "@111 e eu", 0.7)
        self.assertEqual([x["id"] for x, _ in planejar(CFGA, [img, outra])["cands"]], ["m3"])

    def test_anexo_presente_ou_descartado_nao_espera(self):
        for presenca in ("presente", "descartado"):
            m = com(msg(1, "a1", "@111 olha", 0.5), presenca)
            self.assertEqual(len(planejar(CFGA, [m])["cands"]), 1, presenca)

    def test_sem_anexos_ligado_nada_espera(self):
        m = com(msg(1, "a1", "@111 olha", 0.5), "nunca-obtido")
        self.assertEqual(len(planejar({**CFGA, "anexos": []}, [m])["cands"]), 1)

    def test_audio_e_figurinha_pendentes_nao_seguram(self):
        for tipo in ("audio", "sticker", "video"):
            m = com(msg(1, "a1", "@111 olha", 0.5), "nunca-obtido", tipo=tipo)
            self.assertEqual(len(planejar(CFGA, [m])["cands"]), 1, tipo)

    def test_anexo_de_fora_da_janela_ou_posterior_nao_segura(self):
        velho = com(msg(1, "a1", "[foto]", 8), "nunca-obtido")  # 8 min antes: fora de 300 s... e já vencido
        pergunta = msg(2, "a1", "@111", 0.7)
        self.assertEqual(len(planejar(CFGA, [velho, pergunta])["cands"]), 1)
        depois = com(msg(3, "a1", "[foto]", 0.2), "nunca-obtido")
        self.assertEqual([x["id"] for x, _ in planejar(CFGA, [pergunta, depois])["cands"]], ["m2"])

    def test_anexo_alem_da_janela_da_pessoa_nao_segura_mesmo_dentro_do_prazo_de_espera(self):
        cfg = {**CFGA, "anexos_janela_s": 30, "anexo_espera_s": 120}
        img = com(msg(1, "a1", "[foto]", 1.5), "nunca-obtido")  # 90 s atrás, 66 s antes da pergunta: fora de 30 s
        pergunta = msg(2, "a1", "@111", 0.4)
        self.assertEqual(len(planejar(cfg, [img, pergunta])["cands"]), 1)

    def test_nao_espera_pelo_que_seria_omitido_de_qualquer_jeito(self):
        foto = com(msg(1, "a1", "@111 olha", 0.5), "nunca-obtido")
        self.assertEqual(len(planejar({**CFGA, "anexos": ["pdf"]}, [foto])["cands"]), 1)  # foto num Grupo só com pdf
        pdf = com(msg(1, "a1", "@111 olha", 0.5), "nunca-obtido", tipo="document")
        self.assertEqual(planejar({**CFGA, "anexos": ["pdf"]}, [pdf])["cands"], [])        # documento: espera
        self.assertEqual(planejar({**CFGA, "anexos": ["imagem"]}, [pdf])["cands"], [])     # foto mandada como documento
        enorme = {**foto, "anexos": [{**foto["anexos"][0], "tamanho": 400_000_000}]}
        self.assertEqual(len(planejar(CFGA, [enorme])["cands"]), 1)                        # acima do teto: não espera
        sem_tamanho = {**foto, "anexos": [{**foto["anexos"][0], "tamanho": None}]}
        self.assertEqual(planejar(CFGA, [sem_tamanho])["cands"], [])                       # tamanho desconhecido: espera

    def test_o_padrao_de_espera_passa_do_debounce(self):
        from atento import configuracao as cf
        self.assertGreater(cf.PADROES["anexo_espera_s"], cf.PADROES["debounce_s"])


if __name__ == "__main__":
    unittest.main()
