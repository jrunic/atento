import unittest

from auxiliar import AGORA, CFG, MIN, msg
from atento import plano as pl


class Plano(unittest.TestCase):
    def test_debounce_segura_mensagem_recente(self):
        msgs = [msg(1, "a1", "@111 oi", 0.5)]
        self.assertEqual(pl.planejar(CFG, msgs, {}, AGORA)["cands"], [])
        msgs = [msg(1, "a1", "@111 oi", 2)]
        self.assertEqual(len(pl.planejar(CFG, msgs, {}, AGORA)["cands"]), 1)

    def test_provocacao_velha_e_descartada_com_registro(self):
        msgs = [msg(1, "a1", "@111 oi", 25)]
        plano = pl.planejar(CFG, msgs, {}, AGORA)
        self.assertEqual(plano["cands"], [])
        self.assertEqual(plano["descartadas"], [{"id": "m1", "motivo": "velha"}])

    def test_mensagem_vista_nao_volta(self):
        msgs = [msg(1, "a1", "@111 oi", 2)]
        self.assertEqual(pl.planejar(CFG, msgs, {"vistas": ["m1"]}, AGORA)["cands"], [])

    def test_teto_de_candidatas_fica_com_as_mais_recentes_e_registra(self):
        msgs = [msg(i, "a1", "@111 oi", 10 - i) for i in range(1, 6)]
        plano = pl.planejar(CFG, msgs, {}, AGORA)
        self.assertEqual([m["id"] for m, _ in plano["cands"]], ["m3", "m4", "m5"])
        self.assertEqual([d["id"] for d in plano["descartadas"]], ["m1", "m2"])

    def test_tentativas_esgotadas_descartam(self):
        msgs = [msg(1, "a1", "@111 oi", 2)]
        plano = pl.planejar(CFG, msgs, {"tentativas": {"m1": 2}}, AGORA)
        self.assertEqual(plano["cands"], [])
        self.assertEqual(plano["descartadas"][0]["motivo"], "tentativas esgotadas")

    def test_candidata_fora_das_ultimas_mensagens_entra_na_janela(self):
        msgs = [msg(0, "a1", "@111 antiga", 15)] + [msg(i, "a1", "x", 10 - i * 0.1) for i in range(1, 50)]
        plano = pl.planejar(CFG, msgs, {}, AGORA)
        self.assertIn("m0", [m["id"] for m in plano["janela"]])
        cronologica = [m["ocorridaEm"] for m in plano["janela"]]
        self.assertEqual(cronologica, sorted(cronologica))

    def test_fala_propria_nunca_e_candidata(self):
        msgs = [msg(1, None, "@111 eu mesma", 2, direcao="enviada")]
        self.assertEqual(pl.planejar(CFG, msgs, {}, AGORA)["cands"], [])

    def test_janela_respeita_tempo_e_tamanho(self):
        msgs = [msg(i, "a1", "x", 70 - i) for i in range(1, 60)]
        plano = pl.planejar(CFG, msgs, {}, AGORA)
        self.assertLessEqual(len(plano["janela"]), 40)
        self.assertTrue(all(m["ocorridaEm"] >= AGORA - 60 * MIN for m in plano["janela"]))
