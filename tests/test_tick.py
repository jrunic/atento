"""Os 12 testes do Tick em dry-run, mais o do Cursor de monitor parado."""
import unittest

from auxiliar import AGORA, CFG, MIN, Fake, chegada, decisao_para, msg
from atento.erros import ErroAtento
from atento.tick import tick


def cenario(decisao=None, **kw):
    msgs = [msg(1, "a1", "@111 oi", 2)]
    return Fake(msgs, chegadas=[chegada(1)], decisao=decisao, **kw)


class TickDryRun(unittest.TestCase):
    def test_decide_registra_e_so_guarda_ids_no_estado(self):
        f = cenario(decisao_para([(1, "olá")]))
        estado = {}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["candidatas"], relato["respostas"]), (1, 1))
        self.assertEqual(f.eventos("resposta")[0]["texto"], "olá")
        self.assertEqual(estado["vistas"], ["m1"])
        self.assertEqual(estado["a_avaliar"], [])
        self.assertNotIn("decididas", estado)  # dry-run não guarda decisão para um envio futuro
        self.assertNotIn("@111", str(estado))  # o estado não guarda texto de mensagem

    def test_arquivar_roda_em_todo_tick_mesmo_sem_candidata(self):
        f = Fake([msg(1, "a1", "bom dia", 2)], chegadas=[chegada(1)])
        tick(CFG, {}, f.bordas(), AGORA)
        self.assertGreaterEqual(f.chamadas.count("arquivar"), 1)

    def test_sem_provocacao_nao_chama_o_modelo(self):
        f = Fake([msg(1, "a1", "bom dia", 2)], chegadas=[chegada(1)])
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), relato["candidatas"]), ([], 0))

    def test_candidata_omitida_pelo_modelo_e_registrada(self):
        f = cenario({"respostas": [], "silencio": []})
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual(relato["omitidas"], 1)
        self.assertEqual(f.eventos("omitida")[0]["id"], "m1")

    def test_silencio_com_cpf_no_motivo_sai_mascarado(self):
        f = cenario({"respostas": [], "silencio": [{"ref": 1, "motivo": "ele passou 123.456.789-09"}]})
        tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual(f.eventos("silencio")[0]["motivo"], "ele passou [cpf]")

    def test_resposta_recusada_nao_conta_como_omitida(self):
        f = cenario(decisao_para([(1, "  ")]))
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((relato["recusadas"], relato["omitidas"]), (1, 0))
        self.assertEqual(f.eventos("recusada")[0]["id"], "m1")  # o id da mensagem, nunca a Ref
        self.assertEqual(f.eventos("recusada")[0]["tipo"], "marcacao")

    def test_silencio_de_mensagem_que_nao_era_candidata_nao_conta(self):
        msgs = [msg(1, "a1", "bom dia", 3), msg(2, "a1", "@111 oi", 2)]
        f = Fake(msgs, chegadas=[chegada(1), chegada(2)],
                 decisao={"respostas": [], "silencio": [{"ref": 1, "motivo": "x"}, {"ref": 2, "motivo": "y"}]})
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual(relato["silencios"], 1)
        self.assertEqual([e["id"] for e in f.eventos("silencio")], ["m2"])
        self.assertEqual(f.eventos("recusada")[0]["motivo"], "ref de silêncio fora das candidatas")

    def test_estado_nao_guarda_o_que_saiu_da_janela(self):
        f = Fake([msg(2, "a1", "bom dia", 2)], chegadas=[chegada(1), chegada(2)])
        estado = {"tentativas": {"m1": 1, "m2": 1}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((relato["expiradas"], estado["tentativas"]), (1, {"m2": 1}))
        self.assertEqual(f.eventos("expirada"), [{"evento": "expirada", "id": "m1"}])  # registro, não só contagem
        self.assertEqual(estado["a_avaliar"], [])

    def test_falha_ao_arquivar_depois_da_consulta_nao_esconde_o_erro_da_consulta(self):
        f = cenario(ErroAtento("paseo run saiu 1"))
        b = f.bordas()
        chamadas = {"n": 0}

        def arquivar_que_falha_depois():
            chamadas["n"] += 1
            if chamadas["n"] > 1:
                raise ErroAtento("não arquivou")
        b.arquivar = arquivar_que_falha_depois
        with self.assertRaises(ErroAtento) as ctx:
            tick(CFG, {}, b, AGORA)
        self.assertIn("paseo run saiu 1", str(ctx.exception))

    def test_descartadas_entram_na_trilha(self):
        f = Fake([msg(1, "a1", "@111 velha", 25)], chegadas=[chegada(1)])
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual(f.eventos("descartada")[0],
                         {"evento": "descartada", "id": "m1", "motivo": "velha", "tipo": "marcacao"})
        self.assertEqual(len(relato["descartadas"]), 1)

    def test_falha_do_modelo_levanta_arquiva_e_nao_avanca(self):
        f = cenario(ErroAtento("paseo run saiu 1"))
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(estado["a_avaliar"], ["m1"])  # volta no Tick seguinte
        self.assertNotIn("m1", estado.get("vistas", []))
        self.assertNotIn("ultimo_tick_ok_ms", estado)
        self.assertEqual(estado["tentativas"], {"m1": 1})
        self.assertGreaterEqual(f.chamadas.count("arquivar"), 2)

    def test_cursor_parado_ha_mais_que_a_idade_maxima_reinicia_pelo_ponto_de_partida(self):
        f = Fake([], chegadas=[])
        estado = {"cursor": {"marcador": "antigo", "em_ms": AGORA - 90 * 24 * 60 * MIN}}
        relato = tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual((f.marcadores_lidos, relato["reiniciou"]), (["m0"], True))
        self.assertEqual(f.eventos("cursor_reiniciado")[0]["motivo"], "parado há mais que a idade máxima")
        self.assertEqual(estado["cursor"], {"marcador": "m1", "em_ms": AGORA})

    def test_cpf_na_pergunta_registrada_sai_mascarado(self):
        f = Fake([msg(1, "a1", "@111 meu cpf 123.456.789-09", 2)], chegadas=[chegada(1)],
                 decisao=decisao_para([(1, "ok")]))
        tick(CFG, {}, f.bordas(), AGORA)
        pergunta = f.eventos("resposta")[0]["pergunta"]
        self.assertIn("[cpf]", pergunta)
        self.assertNotIn("123.456.789-09", pergunta)

    def test_regras_ilegiveis_nao_gastam_a_tentativa_da_candidata(self):
        f = cenario(decisao_para([(1, "ok")]))
        b = f.bordas()

        def regras_que_falham():
            raise ErroAtento("regras ou contexto do Grupo ilegíveis")
        b.regras = regras_que_falham
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(CFG, estado, b, AGORA)
        self.assertEqual((estado.get("tentativas", {}), estado["a_avaliar"]), ({}, ["m1"]))
