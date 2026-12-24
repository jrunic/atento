"""Áudio transcrito vale como texto; áudio ainda sem transcrição espera; Resposta que encaminha a uma pessoa
fica marcada na Trilha."""
import unittest

from auxiliar import AGORA, CFG, Fake, msg
from atento import configuracao as cf
from atento import plano as pl
from atento.bordas import texto_vigente
from atento.tick import tick


def audio(i, antes_min, estado=None, texto=None):
    m = msg(i, "a1", None, antes_min)
    transcricao = None if estado is None else {"estado": estado, "texto": texto}
    m["anexos"] = [{"tipo": "audio", "transcricao": transcricao}]
    return texto_vigente(m)


def novas(cfg, m):
    return [x["id"] for x in pl.planejar(cfg, [m], {}, AGORA)["novas"]]


class Audio(unittest.TestCase):
    ESPERA = {**CFG, "espera_transcricao_s": 600}

    def test_transcricao_concluida_vira_o_texto_e_aciona_pelo_nome(self):
        m = audio(1, 3, "concluida", "persona, que horas saímos?")
        self.assertEqual(m["conteudo"], "[áudio transcrito] persona, que horas saímos?")
        plano = pl.planejar(self.ESPERA, [m], {}, AGORA)
        self.assertEqual([(x["id"], t) for x, t in plano["cands"]], [("m1", "nome")])

    def test_audio_sem_transcricao_final_espera_ate_o_prazo(self):
        for estado in (None, "pendente"):
            self.assertEqual(novas(self.ESPERA, audio(1, 3, estado)), [], estado)
            self.assertEqual(novas(self.ESPERA, audio(1, 11, estado)), ["m1"], estado)

    def test_estado_final_sem_texto_nao_espera(self):
        for estado in ("falhou", "fora-de-escopo", "concluida"):
            self.assertEqual(novas(self.ESPERA, audio(1, 3, estado)), ["m1"], estado)

    def test_sem_a_chave_nada_espera_e_texto_escrito_nao_e_trocado(self):
        self.assertEqual(novas(CFG, audio(1, 3)), ["m1"])
        m = msg(2, "a1", "legenda", 3)
        m["anexos"] = [{"tipo": "audio", "transcricao": {"estado": "concluida", "texto": "outra"}}]
        self.assertEqual(texto_vigente(m)["conteudo"], "legenda")
        self.assertEqual(novas(self.ESPERA, texto_vigente(m)), ["m2"])


class DoisTicks(unittest.TestCase):
    def test_o_audio_espera_num_tick_e_e_respondido_no_seguinte(self):
        cfg = {**CFG, "espera_transcricao_s": 600}
        decisao = {"respostas": [{"ref": 1, "texto": "às nove", "base": "pasta", "motivo": "x"}], "silencio": []}
        estado = {"cursor": {"marcador": "m0", "em_ms": AGORA}}
        primeiro = Fake([audio(1, 3, "pendente")], chegadas=[{"tipo": "mensagem", "mensagemId": "m1"}], decisao=decisao)
        relato = tick(cfg, estado, primeiro.bordas(), AGORA)
        self.assertEqual((relato["candidatas"], estado["a_avaliar"], estado.get("vistas", [])), (0, ["m1"], []))
        segundo = Fake([audio(1, 4, "concluida", "persona, que horas?")], decisao=decisao)
        relato = tick(cfg, estado, segundo.bordas(), AGORA)
        self.assertEqual((relato["candidatas"], relato["respostas"]), (1, 1))


class Encaminhamento(unittest.TestCase):
    MARCA = {**CFG, "marcar_encaminhamento": True}

    def test_o_esquema_e_o_pedido_so_mudam_com_a_chave(self):
        item = lambda c: pl.esquema_da_decisao(c)["properties"]["respostas"]["items"]
        self.assertNotIn("encaminhar", item(CFG)["properties"])
        self.assertIn("encaminhar", item(self.MARCA)["required"])
        m = msg(1, "a1", "persona, oi", 3)
        plano = {"janela": [m], "cands": [(m, "nome")]}
        self.assertNotIn("encaminhar", pl.montar_pedido(CFG, plano, {}, "R", "C"))
        self.assertIn("`encaminhar`", pl.montar_pedido(self.MARCA, plano, {}, "R", "C"))

    def test_a_trilha_marca_a_resposta_que_encaminha(self):
        for marca, esperado in ((True, True), (False, None)):
            decisao = {"respostas": [{"ref": 1, "texto": "fale com a equipe", "base": "conversa", "motivo": "x",
                                      "encaminhar": marca}], "silencio": []}
            f = Fake([msg(1, "a1", "persona, muda meu hotel?", 3)], chegadas=[{"tipo": "mensagem", "mensagemId": "m1"}],
                     decisao=decisao)
            tick(self.MARCA, {"cursor": {"marcador": "m0", "em_ms": AGORA}}, f.bordas(), AGORA)
            [r] = [e for e in f.registros if e["evento"] == "resposta"]
            self.assertIs(r.get("encaminhar"), esperado)


class Chaves(unittest.TestCase):
    def test_padroes_desligados(self):
        self.assertEqual(cf.PADROES["espera_transcricao_s"], 0)
        self.assertIs(cf.PADROES["marcar_encaminhamento"], False)


if __name__ == "__main__":
    unittest.main()
