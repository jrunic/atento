"""A Decisão separada por Candidata: o que o Tick e a repetição de um dia compartilham."""
import unittest

from atento.plano import classificar_decisao, planejar
from auxiliar import AGORA, CFG, decisao_para, msg


def _plano():
    msgs = [msg(1, "a1", "@111 primeira", 3), msg(2, "a1", "@111 segunda", 2.5), msg(3, "a2", "@111 terceira", 2)]
    plano = planejar(CFG, msgs, {}, AGORA)
    assert [m["id"] for m, _ in plano["cands"]] == ["m1", "m2", "m3"]
    return plano


class ClassificarDecisao(unittest.TestCase):
    def test_separa_resposta_silencio_omitida_e_recusada(self):
        decisao = {"respostas": [{"ref": 1, "texto": "oi", "base": "conversa", "motivo": "x"},
                                 {"ref": 9, "texto": "fora", "base": "conversa", "motivo": "x"}],
                   "silencio": [{"ref": 2, "motivo": "pergunta sem cpf 123.456.789-09"}]}
        c = classificar_decisao(CFG, _plano(), decisao)
        self.assertEqual([(m["id"], t) for m, t in c["ok"]], [("m1", "oi")])
        self.assertEqual(c["recusadas"], [(9, "ref fora das candidatas")])
        self.assertEqual(c["silenciadas"], {"m2": "pergunta sem cpf [cpf]"})
        self.assertEqual(c["omitidas"], ["m3"])
        self.assertEqual(sorted(c["refs"]), [1, 2, 3])

    def test_candidata_recusada_nao_conta_como_omitida(self):
        c = classificar_decisao(CFG, _plano(), decisao_para([(1, "")]))
        self.assertEqual(c["ok"], [])
        self.assertEqual([r for r, _ in c["recusadas"]], [1])
        self.assertEqual(c["omitidas"], ["m2", "m3"])

    def test_silencio_de_ref_que_nao_e_candidata_nao_vira_silencio(self):
        plano = _plano()
        plano["janela"].insert(0, msg(0, "a3", "conversa de fundo", 5))
        c = classificar_decisao(CFG, plano, {"respostas": [], "silencio": [{"ref": 1, "motivo": "x"}]})
        self.assertEqual(c["silenciadas"], {})
        self.assertEqual([r for r, _ in c["recusadas"]], [1])

    def test_decisao_fora_do_esquema_levanta(self):
        from atento.erros import ErroAtento
        with self.assertRaises(ErroAtento):
            classificar_decisao(CFG, _plano(), {"respostas": "x", "silencio": []})


if __name__ == "__main__":
    unittest.main()
