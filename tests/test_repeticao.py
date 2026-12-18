"""Repetir um dia: o núcleo, com bordas falsas. Dado sintético."""
import copy
import unittest

from atento.erros import ErroAtento
from atento.repeticao import BordasRepeticao, repetir
from auxiliar import CFG, MIN, decisao_para

INI = 1_000_008_000_000  # 09/09/2001 00:00 no fuso -4 (o de CFG)
FIM = INI + 24 * 60 * MIN


def m(i, autor, texto, minuto, **extra):
    """Mensagem em `minuto` depois do início do dia (negativo = antes dele)."""
    return {"id": f"m{i}", "autorId": autor, "conteudo": texto, "direcao": "recebida",
            "ocorridaEm": INI + int(minuto * MIN), "citacao": None, **extra}


class Mundo:
    """As bordas falsas da repetição: guardam o que foi pedido."""

    def __init__(self, decisao=None, parada=()):
        self.decisao, self.pedidos, self.arquivadas, self.paradas = decisao, [], 0, list(parada)
        self.consultas_erro = []

    def bordas(self):
        return BordasRepeticao(consultar=self._consultar, nomes=lambda: {"a1": "Ana Silva"},
                               regras=lambda: ("REGRAS", "CONTEXTO"), arquivar=self._arquivar, parado=self._parado)

    def _consultar(self, pedido, esquema):
        self.pedidos.append(pedido)
        if self.consultas_erro:
            erro = self.consultas_erro.pop(0)
            if erro:
                raise erro
        return self.decisao if self.decisao is not None else {"respostas": [], "silencio": []}

    def _arquivar(self):
        self.arquivadas += 1

    def _parado(self):
        return self.paradas.pop(0) if self.paradas else False


def rodar(msgs, cfg=CFG, mundo=None, **kw):
    mundo = mundo or Mundo()
    return repetir(cfg, msgs, INI, FIM, mundo.bordas(), **kw), mundo


class Candidatas(unittest.TestCase):
    def test_a_marcacao_do_dia_e_candidata_e_o_modelo_decide(self):
        r, mundo = rodar([m(1, "a1", "@111 oi", 10)], mundo=Mundo(decisao_para([(1, "olá")])))
        (c,) = r["candidatas"]
        self.assertEqual((c["id"], c["tipo"], c["decisao"], c["texto"]), ("m1", "marcacao", "responde", "olá"))
        self.assertEqual(c["hora_ms"], INI + 10 * MIN)
        self.assertEqual(r["chamadas_ao_modelo"], 1)
        self.assertEqual(len(mundo.pedidos), 1)
        self.assertEqual(mundo.arquivadas, 1)

    def test_mensagem_anterior_ao_dia_e_contexto_e_nao_candidata(self):
        r, mundo = rodar([m(0, "a1", "@111 era de ontem", -10), m(1, "a1", "@111 oi", 10)])
        self.assertEqual([c["id"] for c in r["candidatas"]], ["m1"])
        self.assertIn("era de ontem", mundo.pedidos[0])  # a Janela leva o que veio antes do dia

    def test_sem_modelo_nao_consulta_e_conta_as_consultas_previstas(self):
        r, mundo = rodar([m(1, "a1", "@111 oi", 10), m(2, "a1", "@111 de novo", 100)], com_modelo=False)
        self.assertEqual(mundo.pedidos, [])
        self.assertEqual(r["chamadas_ao_modelo"], 0)
        self.assertEqual(r["consultas_previstas"], 2)
        self.assertEqual({c["decisao"] for c in r["candidatas"]}, {"sem consulta"})
        self.assertEqual(r["totais"]["sem_consulta"], 2)

    def test_o_modo_sem_modelo_nao_precisa_de_bordas(self):
        r = repetir(CFG, [m(1, "a1", "@111 oi", 10)], INI, FIM, None, com_modelo=False)
        self.assertEqual(len(r["candidatas"]), 1)

    def test_o_teto_do_lote_descarta_e_a_descartada_nao_e_perdida(self):
        msgs = [m(i, f"a{i}", "@111 oi", 20 + i * 0.01) for i in range(1, 5)]
        msgs.append(m(9, "p-tel", "respondi", 21))
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual(len(r["candidatas"]), 3)
        (d,) = r["descartadas"]
        self.assertEqual((d["id"], d["motivo"], d["tipo"]), ("m1", "acima do teto do lote", "marcacao"))
        self.assertTrue(d["fala_de_entao"])
        self.assertEqual(r["perdidas_pelo_gatilho"], [])

    def test_a_idade_maxima_descarta_com_passo_grande(self):
        r, _ = rodar([m(1, "a1", "@111 oi", 1)], com_modelo=False, passo_ms=30 * MIN)
        self.assertEqual([(d["id"], d["motivo"]) for d in r["descartadas"]], [("m1", "velha")])
        self.assertEqual(r["candidatas"], [])


class FimDoDia(unittest.TestCase):
    def test_a_mensagem_dos_ultimos_segundos_amadurece_e_e_avaliada(self):
        msgs = [m(1, "a1", "@111 quase meia-noite", 24 * 60 - 0.5), m(2, "p-tel", "respondi", 24 * 60 - 0.17)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual([c["id"] for c in r["candidatas"]], ["m1"])
        self.assertTrue(r["candidatas"][0]["fala_de_entao"])
        self.assertEqual(r["perdidas_pelo_gatilho"], [])  # o Gatilho a apontou: não é perdida

    def test_com_passo_grande_a_marcacao_de_quatro_minutos_antes_do_fim_nao_some(self):
        r, _ = rodar([m(1, "a1", "@111 perto do fim", 24 * 60 - 4)], com_modelo=False, passo_ms=5 * MIN)
        self.assertEqual([c["id"] for c in r["candidatas"]], ["m1"])

    def test_mensagem_no_instante_do_fim_e_do_dia_seguinte(self):
        msgs = [m(1, "a1", "@111 dentro", 100), m(2, "a1", "@111 já é do outro dia", 24 * 60)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual(r["mensagens_lidas"], 1)
        self.assertEqual([c["id"] for c in r["candidatas"]], ["m1"])


class Lote(unittest.TestCase):
    def test_a_decisao_cai_na_candidata_certa_com_fala_da_persona_entre_duas(self):
        msgs = [m(1, "a1", "@111 primeira", 10), m(2, "p-tel", "fala-do-meio", 10.01), m(3, "a2", "@111 segunda", 10.02)]
        decisao = {"respostas": [{"ref": 2, "texto": "para a segunda", "base": "conversa", "motivo": "x"}],
                   "silencio": [{"ref": 1, "motivo": "calo na primeira"}]}
        r, mundo = rodar(msgs, mundo=Mundo(decisao))
        por_id = {c["id"]: c for c in r["candidatas"]}
        self.assertEqual((por_id["m3"]["decisao"], por_id["m3"].get("texto")), ("responde", "para a segunda"))
        self.assertEqual((por_id["m1"]["decisao"], por_id["m1"]["motivo"]), ("silencio", "calo na primeira"))
        self.assertNotIn("fala-do-meio", mundo.pedidos[0])  # a fala depois da mais antiga do Lote não vai ao modelo


class Truncamento(unittest.TestCase):
    def test_mensagem_e_resposta_saem_truncadas_como_a_trilha(self):
        longa = "@111 " + "x" * 400
        decisao = decisao_para([(1, "y" * 300)])
        r, _ = rodar([m(1, "a1", longa, 10)], mundo=Mundo(decisao))
        c = r["candidatas"][0]
        self.assertEqual((len(c["mensagem"]), len(c["texto"])), (200, 200))


class FalaNoMesmoInstante(unittest.TestCase):
    def test_fala_no_mesmo_milissegundo_nao_e_resposta_da_persona(self):
        r, _ = rodar([m(1, "a1", "@111 oi", 10), m(2, "p-tel", "no mesmo instante", 10)], com_modelo=False)
        self.assertFalse(r["candidatas"][0]["fala_de_entao"])


class FusoDasHoras(unittest.TestCase):
    def test_as_horas_por_resposta_seguem_o_fuso_pedido(self):
        msgs = [m(1, "a1", "@111 um", 10)]
        a, _ = rodar(msgs, mundo=Mundo(decisao_para([(1, "r")])), fuso_horas=-4)
        b, _ = rodar(msgs, mundo=Mundo(decisao_para([(1, "r")])), fuso_horas=-3)
        self.assertEqual(a["respostas_por_hora"][0]["hora"], "2001-09-09 00")
        self.assertEqual(b["respostas_por_hora"][0]["hora"], "2001-09-09 01")


class FalaDeEntao(unittest.TestCase):
    def test_a_fala_da_persona_em_ate_dois_minutos_marca_a_candidata(self):
        msgs = [m(1, "a1", "@111 um", 10), m(2, "p-tel", "resposta", 11.5),
                m(3, "a1", "@111 dois", 50), m(4, "p-tel", "tarde", 53)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual({c["id"]: c["fala_de_entao"] for c in r["candidatas"]}, {"m1": True, "m3": False})

    def test_provocacao_respondida_e_nao_apontada_vai_para_as_perdidas(self):
        msgs = [m(1, "a1", "bom dia", 10), m(2, "p-tel", "oi", 10.5), m(3, "a1", "sem resposta", 40)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual(r["candidatas"], [])
        self.assertEqual([p["id"] for p in r["perdidas_pelo_gatilho"]], ["m1"])
        self.assertEqual(r["totais"]["perdidas_pelo_gatilho"], 1)

    def test_a_fala_posterior_a_candidata_nao_vai_ao_modelo_e_a_anterior_vai(self):
        msgs = [m(1, "p-tel", "fala-anterior", 5), m(2, "a1", "@111 oi", 10), m(3, "p-tel", "fala-de-entao", 10.5),
                m(4, "a2", "conversa-depois", 10.7)]
        r, mundo = rodar(msgs)
        self.assertEqual(len(mundo.pedidos), 1)
        pedido = mundo.pedidos[0]
        self.assertIn("fala-anterior", pedido)
        self.assertNotIn("fala-de-entao", pedido)
        self.assertIn("conversa-depois", pedido)
        self.assertTrue(r["candidatas"][0]["fala_de_entao"])  # e o relato sabe que ela falou


    def test_a_fala_da_persona_logo_depois_de_outra_dela_nao_e_provocacao_perdida(self):
        msgs = [m(1, "p-tel", "primeira fala", 10), m(2, "p-tel", "segunda fala", 10.5)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual(r["perdidas_pelo_gatilho"], [])


class SemEfeito(unittest.TestCase):
    def test_as_bordas_da_repeticao_nao_enviam_nem_gravam(self):
        campos = set(BordasRepeticao.__dataclass_fields__)
        self.assertEqual(campos, {"consultar", "nomes", "regras", "arquivar", "parado"})

    def test_as_mensagens_recebidas_nao_mudam(self):
        msgs = [m(1, "a1", "@111 oi", 10), m(2, "p-tel", "x", 10.5)]
        antes = copy.deepcopy(msgs)
        rodar(msgs)
        self.assertEqual(msgs, antes)

    def test_aceita_as_mensagens_fora_de_ordem(self):
        msgs = [m(2, "a1", "@111 dois", 50), m(1, "a1", "@111 um", 10)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual([c["id"] for c in r["candidatas"]], ["m1", "m2"])


class Falhas(unittest.TestCase):
    def test_falha_do_modelo_fica_no_relato_e_o_dia_segue(self):
        mundo = Mundo()
        mundo.consultas_erro = [ErroAtento("paseo run saiu 1"), None]
        r, _ = rodar([m(1, "a1", "@111 um", 10), m(2, "a1", "@111 dois", 60)], mundo=mundo)
        a, b = r["candidatas"]
        self.assertEqual((a["decisao"], a["motivo"]), ("sem decisao", "paseo run saiu 1"))
        self.assertEqual(b["decisao"], "omitida")
        self.assertEqual(r["falhas"], 1)
        self.assertEqual(r["chamadas_ao_modelo"], 2)
        self.assertEqual(mundo.arquivadas, 2)  # arquivou mesmo com a consulta falhando

    def test_erro_que_nao_e_do_atento_so_diz_o_tipo(self):
        mundo = Mundo()
        mundo.consultas_erro = [KeyError("texto de mensagem secreto")]
        r, _ = rodar([m(1, "a1", "@111 um", 10)], mundo=mundo)
        self.assertEqual(r["candidatas"][0]["motivo"], "KeyError")

    def test_parada_no_meio_do_dia_para_as_consultas_e_o_relato_fica(self):
        mundo = Mundo(parada=[False, True])
        r, _ = rodar([m(1, "a1", "@111 um", 10), m(2, "a1", "@111 dois", 60), m(3, "a1", "@111 tres", 120)],
                     mundo=mundo)
        self.assertEqual([c["decisao"] for c in r["candidatas"]], ["omitida", "sem decisao", "sem decisao"])
        self.assertEqual(r["candidatas"][1]["motivo"], "parada de emergência")
        self.assertTrue(r["parada"])
        self.assertEqual(r["chamadas_ao_modelo"], 1)
        self.assertEqual(len(mundo.pedidos), 1)  # depois da parada nem se pergunta de novo


class Relato(unittest.TestCase):
    def test_respostas_por_hora_marcam_as_que_passariam_do_limite_sem_cortar(self):
        cfg = {**CFG, "max_respostas_hora": 1, "janela_min": 10}  # janela curta: cada consulta vê só a sua mensagem
        msgs = [m(1, "a1", "@111 um", 10), m(2, "a1", "@111 dois", 30)]
        decisao = {"respostas": [{"ref": 1, "texto": "r", "base": "conversa", "motivo": "x"}], "silencio": []}
        r, _ = rodar(msgs, cfg=cfg, mundo=Mundo(decisao))
        self.assertEqual([c["decisao"] for c in r["candidatas"]], ["responde", "responde"])
        (h,) = r["respostas_por_hora"]
        self.assertEqual((h["respostas"], h["acima_do_limite"]), (2, True))

    def test_no_limite_exato_do_grupo_nao_passa(self):
        cfg = {**CFG, "max_respostas_hora": 2, "janela_min": 10}
        msgs = [m(1, "a1", "@111 um", 10), m(2, "a1", "@111 dois", 30)]
        decisao = {"respostas": [{"ref": 1, "texto": "r", "base": "conversa", "motivo": "x"}], "silencio": []}
        r, _ = rodar(msgs, cfg=cfg, mundo=Mundo(decisao))
        self.assertEqual([(h["respostas"], h["acima_do_limite"]) for h in r["respostas_por_hora"]], [(2, False)])

    def test_lacuna_so_acima_de_tres_horas(self):
        tres_horas = 180
        r, _ = rodar([m(1, "a1", "a", 0), m(2, "a1", "b", tres_horas)], com_modelo=False)
        self.assertEqual(r["lacunas"], [(INI + tres_horas * MIN, FIM)])  # 3 h exatas entre as duas não é lacuna

    def test_a_cobertura_traz_contagem_extremos_e_lacunas(self):
        msgs = [m(1, "a1", "a", 10), m(2, "a1", "b", 20)]
        r, _ = rodar(msgs, com_modelo=False)
        self.assertEqual((r["mensagens_lidas"], r["primeira_ms"], r["ultima_ms"]), (2, INI + 10 * MIN, INI + 20 * MIN))
        self.assertEqual(r["lacunas"], [(INI + 20 * MIN, FIM)])  # a de 00:00 a 00:10 é curta

    def test_dia_sem_mensagem_tem_uma_lacuna_do_dia_inteiro(self):
        r, _ = rodar([m(0, "a1", "ontem", -5)], com_modelo=False)
        self.assertEqual((r["mensagens_lidas"], r["primeira_ms"], r["lacunas"]), (0, None, [(INI, FIM)]))

    def test_recusada_pela_validacao_fica_no_relato(self):
        mundo = Mundo(decisao_para([(1, "--começa com traços")]))
        r, _ = rodar([m(1, "a1", "@111 um", 10)], mundo=mundo)
        self.assertEqual((r["candidatas"][0]["decisao"], r["candidatas"][0]["motivo"]), ("recusada", "texto começa com --"))

    def test_silencio_do_modelo_fica_com_o_motivo(self):
        mundo = Mundo({"respostas": [], "silencio": [{"ref": 1, "motivo": "já respondido"}]})
        r, _ = rodar([m(1, "a1", "@111 um", 10)], mundo=mundo)
        self.assertEqual((r["candidatas"][0]["decisao"], r["candidatas"][0]["motivo"]), ("silencio", "já respondido"))
        self.assertEqual(r["totais"]["silencio"], 1)


if __name__ == "__main__":
    unittest.main()
