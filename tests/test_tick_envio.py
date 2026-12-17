"""O Envio no Tick: Resposta decidida guardada, pedido, confirmação, falhas e Limite do Grupo."""
import unittest

from auxiliar import AGORA, CFG, ENVIA, MIN, Fake, chegada, decisao_para, msg
from atento.envio import identificador_de_envio
from atento.erros import ErroAtento, ErroEnvioPermanente
from atento.tick import tick


def provocacoes(n, **kw):
    msgs = [msg(i, "a1", f"@111 pergunta {i}", 3 - i * 0.1) for i in range(1, n + 1)]
    return Fake(msgs, chegadas=[chegada(i) for i in range(1, n + 1)],
                decisao=decisao_para([(i, f"resposta {i}") for i in range(1, n + 1)]), **kw)


def ident(i):
    return identificador_de_envio(ENVIA, f"m{i}")


class EnvioLigado(unittest.TestCase):
    def test_resposta_vira_um_pedido_com_identificador_estavel(self):
        f = provocacoes(1)
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.envios, [(ident(1), "resposta 1")])
        self.assertEqual((relato["enviadas"], relato["pendentes"], relato["falharam"]), (1, 0, 0))
        self.assertEqual(estado["decididas"], {})  # pedido aceito: o texto sai do estado
        self.assertEqual(estado["enviados"], {ident(1): AGORA})
        self.assertEqual(estado["envios_hora"], [AGORA])
        self.assertEqual(estado["a_confirmar"], {})
        self.assertEqual(estado["respondidas"]["m1"]["destino"], "pedido")
        self.assertEqual(estado["ultimo_tick_ok_ms"], AGORA)
        self.assertEqual(f.eventos("envio")[0]["estado"], "enviado")

    def test_estado_antes_do_pedido_ja_guarda_o_texto_decidido(self):
        f = provocacoes(1)
        tick(ENVIA, {}, f.bordas(), AGORA)
        antes_do_pedido = [g for g in f.gravacoes if "m1" in g.get("decididas", {})]
        self.assertTrue(antes_do_pedido)
        self.assertEqual(antes_do_pedido[0]["decididas"]["m1"]["texto"], "resposta 1")

    def test_o_estado_nunca_guarda_o_texto_da_mensagem_do_grupo(self):
        f = provocacoes(1)
        estado = {}
        tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertNotIn("pergunta", str(estado))
        self.assertNotIn("pergunta", str(f.gravacoes))  # nenhuma gravação intermediária leva o texto do Grupo

    def test_com_o_envio_desligado_nenhum_pedido_e_o_estado_nao_guarda_decisao(self):
        f = provocacoes(1)
        estado = {}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(f.pedidos, [])
        self.assertNotIn("decididas", estado)

    def test_desligar_o_envio_apaga_o_texto_guardado(self):
        f = provocacoes(1)
        estado = {"decididas": {"m1": {"texto": "x", "em": AGORA - MIN}}}
        tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(estado["decididas"], {})
        self.assertEqual(f.pedidos, [])
        self.assertEqual(f.eventos("descartada")[0]["motivo"], "envio desligado")


class Retencao(unittest.TestCase):
    def test_o_tick_poda_o_que_passou_da_retencao(self):
        dia = 24 * 60 * MIN
        estado = {"enviados": {"velho": AGORA - dia - 1, "novo": AGORA - MIN},
                  "respondidas": {"m1": {"destino": "pedido", "em_ms": AGORA - dia - 1}},
                  "envios_hora": [AGORA - 61 * MIN]}
        tick(ENVIA, estado, Fake([], chegadas=[]).bordas(), AGORA)
        self.assertEqual((list(estado["enviados"]), estado["respondidas"], estado["envios_hora"]),
                         (["novo"], {}, []))


class FalhaDoPedido(unittest.TestCase):
    def test_falha_transitoria_guarda_a_resposta_e_o_tick_seguinte_reenvia_sem_consultar(self):
        f = provocacoes(1)
        f.erros_de_envio = [ErroAtento("malote enviar saiu 4")]
        estado = {}
        with self.assertRaises(ErroAtento) as ctx:
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(str(ctx.exception), "malote enviar saiu 4")
        self.assertEqual(estado["decididas"]["m1"]["texto"], "resposta 1")
        self.assertNotIn("ultimo_tick_ok_ms", estado)
        tentativas = dict(estado["tentativas"])
        g = Fake([], chegadas=[])  # Tick seguinte sem nada novo
        relato = tick(ENVIA, estado, g.bordas(), AGORA + MIN)
        self.assertEqual(g.envios, [(ident(1), "resposta 1")])  # o mesmo texto e o mesmo identificador
        self.assertEqual(g.consultas(), [])
        self.assertEqual(estado["tentativas"], tentativas)  # sem gastar tentativa da Candidata
        self.assertEqual((relato["enviadas"], estado["decididas"]), (1, {}))

    def test_o_reenvio_acontece_mesmo_com_a_leitura_do_diario_falhando(self):
        estado = {"decididas": {"m1": {"texto": "resposta 1", "em": AGORA - MIN}},
                  "cursor": {"marcador": "m0", "em_ms": AGORA - MIN}}
        g = Fake([], chegadas=[])
        bordas = g.bordas()

        def quebra(marcador):
            raise ErroAtento("malote chegadas saiu 5")
        bordas.diario = quebra
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, bordas, AGORA)
        self.assertEqual(g.envios, [(ident(1), "resposta 1")])

    def test_falha_permanente_descarta_e_nao_repete(self):
        f = provocacoes(1)
        f.erros_de_envio = [ErroEnvioPermanente("malote enviar saiu 3")]
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(estado["decididas"], {})
        self.assertEqual(f.eventos("descartada")[0]["motivo"], "falha permanente do Envio")
        g = Fake([], chegadas=[])
        tick(ENVIA, estado, g.bordas(), AGORA + MIN)
        self.assertEqual(g.pedidos, [])

    def test_uma_falha_nao_impede_o_pedido_seguinte_mas_o_tick_sai_com_erro(self):
        f = provocacoes(2)
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5"), None]
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.envios, [(ident(2), "resposta 2")])
        self.assertEqual(list(estado["decididas"]), ["m1"])
        self.assertIn(ident(2), estado["enviados"])

    def test_resposta_decidida_que_passou_da_idade_maxima_e_descartada(self):
        estado = {"decididas": {"m1": {"texto": "x", "em": AGORA - 21 * MIN}}}
        g = Fake([], chegadas=[])
        tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertEqual((g.pedidos, estado["decididas"]), ([], {}))
        self.assertEqual(g.eventos("descartada")[0]["motivo"], "idade")


class ConfirmacaoDoEnvio(unittest.TestCase):
    def test_falhou_e_erro_do_tick(self):
        f = provocacoes(1)
        f.estados_do_envio = {ident(1): "falhou"}
        estado = {}
        with self.assertRaises(ErroAtento) as ctx:
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertIn("falhou", str(ctx.exception))
        self.assertEqual(estado["a_confirmar"], {})
        self.assertNotIn("ultimo_tick_ok_ms", estado)

    def test_envio_pendente_que_falhou_depois_e_erro_do_tick_e_sai_da_lista(self):
        estado = {"a_confirmar": {ident(1): AGORA - 2 * MIN}}
        g = Fake([], chegadas=[])
        g.estados_do_envio = {ident(1): "falhou"}
        with self.assertRaises(ErroAtento) as ctx:
            tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertIn("falhou", str(ctx.exception))
        self.assertEqual(estado["a_confirmar"], {})
        self.assertEqual(g.eventos("envio")[0]["estado"], "falhou")

    def test_pendente_fica_a_confirmar_e_e_reconsultado_em_tick_sem_candidata(self):
        f = provocacoes(1)
        f.estados_do_envio = {ident(1): "pendente"}
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["pendentes"], estado["a_confirmar"]), (1, {ident(1): AGORA}))
        g = Fake([], chegadas=[])
        g.estados_do_envio = {ident(1): "enviado"}
        tick(ENVIA, estado, g.bordas(), AGORA + 2 * MIN)
        self.assertIn(("confirmar", ident(1)), g.chamadas)
        self.assertEqual(estado["a_confirmar"], {})
        self.assertEqual(g.eventos("envio")[0]["estado"], "enviado")

    def test_pendente_alem_de_dez_minutos_e_erro_uma_vez_e_sai_da_lista(self):
        estado = {"a_confirmar": {ident(1): AGORA - 11 * MIN}}
        g = Fake([], chegadas=[])
        g.estados_do_envio = {ident(1): "pendente"}
        with self.assertRaises(ErroAtento) as ctx:
            tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertIn("pode ainda sair", str(ctx.exception))
        self.assertEqual(estado["a_confirmar"], {})
        h = Fake([], chegadas=[])
        tick(ENVIA, estado, h.bordas(), AGORA + MIN)  # não repete o erro
        self.assertEqual(h.eventos("envio"), [])

    def test_estado_desconhecido_conta_como_pendente(self):
        f = provocacoes(1)
        f.estados_do_envio = {ident(1): "desconhecido"}
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["pendentes"], list(estado["a_confirmar"])), (1, [ident(1)]))


class LimiteDoGrupo(unittest.TestCase):
    def test_candidata_sem_vaga_nem_vai_ao_modelo(self):
        f = provocacoes(3)
        cfg = {**ENVIA, "max_respostas_hora": 2}
        estado = {}
        relato = tick(cfg, estado, f.bordas(), AGORA)
        self.assertEqual(len(f.envios), 2)
        self.assertEqual(relato["limite"], 1)
        pedido = f.consultas()[0][1]
        self.assertNotIn("pergunta 1", pedido.split("# Mensagens a avaliar")[1])  # a mais antiga ficou sem vaga
        self.assertEqual([(e["id"], e["motivo"]) for e in f.eventos("descartada")], [("m1", "limite do Grupo")])
        self.assertEqual(estado["vistas"], ["m1", "m2", "m3"])  # a Candidata se resolveu: não volta

    def test_teto_cheio_nao_consulta_o_modelo(self):
        f = provocacoes(1)
        cfg = {**ENVIA, "max_respostas_hora": 1}
        estado = {"envios_hora": [AGORA - 5 * MIN]}
        relato = tick(cfg, estado, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), f.pedidos, relato["limite"]), ([], [], 1))

    def test_resposta_decidida_ocupa_vaga_ate_o_pedido(self):
        f = provocacoes(1)
        cfg = {**ENVIA, "max_respostas_hora": 1}
        estado = {"decididas": {"m9": {"texto": "x", "em": AGORA - MIN}}}
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5")]
        with self.assertRaises(ErroAtento):
            tick(cfg, estado, f.bordas(), AGORA)
        self.assertEqual(f.consultas(), [])  # a vaga é da decidida de antes

    def test_limite_conferido_de_novo_antes_do_pedido(self):
        estado = {"envios_hora": [AGORA - 5 * MIN, AGORA - 4 * MIN],
                  "decididas": {"m1": {"texto": "x", "em": AGORA - MIN}}}
        cfg = {**ENVIA, "max_respostas_hora": 2}
        g = Fake([], chegadas=[])
        tick(cfg, estado, g.bordas(), AGORA)
        self.assertEqual(g.pedidos, [])
        self.assertEqual(g.eventos("descartada")[0]["motivo"], "limite do Grupo")
        self.assertEqual(estado["decididas"], {})

    def test_com_o_envio_desligado_o_limite_nao_se_aplica(self):
        f = provocacoes(3)
        relato = tick({**CFG, "max_respostas_hora": 1}, {}, f.bordas(), AGORA)
        self.assertEqual((relato["respostas"], relato["limite"]), (3, 0))

    def test_pedido_que_falha_nao_conta_no_limite_e_o_reenvio_conta_uma_vez(self):
        f = provocacoes(1)
        f.erros_de_envio = [ErroAtento("malote enviar saiu 4")]
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(estado.get("envios_hora", []), [])
        tick(ENVIA, estado, Fake([], chegadas=[]).bordas(), AGORA + MIN)
        self.assertEqual(estado["envios_hora"], [AGORA + MIN])


class ParadaNoEnvio(unittest.TestCase):
    def test_parada_criada_entre_a_consulta_e_o_envio_nao_deixa_sair_nada(self):
        f = provocacoes(1)
        f.parar_apos_consulta = True
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((f.pedidos, relato["parado"]), ([], True))
        self.assertIn("parado_em", estado)
        self.assertEqual(estado["decididas"]["m1"]["texto"], "resposta 1")  # guardada, não perdida

    def test_parada_entre_o_primeiro_e_o_segundo_envio_do_lote(self):
        f = provocacoes(2)
        f.parar_apos_envio = True
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.envios, [(ident(1), "resposta 1")])
        self.assertEqual((relato["parado"], list(estado["decididas"])), (True, ["m2"]))

    def test_parada_no_meio_ainda_reporta_o_erro_de_um_envio_anterior(self):
        f = provocacoes(2)
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5"), None]
        f.sequencia_de_paradas = [False, False, False, True]  # início, consulta, 1º envio livres; 2º envio parado
        with self.assertRaises(ErroAtento):
            tick(ENVIA, {}, f.bordas(), AGORA)

    def test_resposta_ja_pedida_pula_sem_pedir_de_novo_e_sai_do_estado(self):
        estado = {"decididas": {"m1": {"texto": "x", "em": AGORA - MIN}}, "enviados": {ident(1): AGORA - MIN}}
        g = Fake([], chegadas=[])
        tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertEqual((g.pedidos, estado["decididas"]), ([], {}))
        self.assertEqual(estado["envios_hora"], [])  # e não conta no Limite


class Retomada(unittest.TestCase):
    def test_resposta_decidida_antes_da_parada_nao_sai_depois_dela(self):
        estado = {"parado_em": AGORA - 5 * MIN, "decididas": {"m1": {"texto": "x", "em": AGORA - 8 * MIN}}}
        g = Fake([], chegadas=[])
        tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertEqual((g.pedidos, estado["decididas"]), ([], {}))
        self.assertEqual(g.eventos("descartada")[0]["motivo"], "retomada da parada")

    def test_tick_parado_apaga_a_resposta_decidida_mais_velha_que_a_idade_maxima(self):
        estado = {"decididas": {"m1": {"texto": "x", "em": AGORA - 30 * MIN},
                                "m2": {"texto": "y", "em": AGORA - 5 * MIN}}}
        g = Fake([], chegadas=[])
        g.parada = True
        tick(ENVIA, estado, g.bordas(), AGORA)
        self.assertEqual(list(estado["decididas"]), ["m2"])


if __name__ == "__main__":
    unittest.main()
