"""O Limite Total no Tick: corte antes da consulta, descarte da Resposta decidida, trava e vaga só do pedido aceito."""
import fcntl
import os
import tempfile
import unittest

from auxiliar import AGORA, CFG, ENVIA, MIN, Fake, chegada, decisao_para, msg
from atento.erros import ErroAtento, ErroEnvioPermanente
from atento.limite_total import NOME_DA_TRAVA, LimiteTotal
from atento.tick import tick


def provocacoes(n, **kw):
    msgs = [msg(i, "a1", f"@111 pergunta {i}", 3 - i * 0.1) for i in range(1, n + 1)]
    return Fake(msgs, chegadas=[chegada(i) for i in range(1, n + 1)],
                decisao=decisao_para([(i, f"resposta {i}") for i in range(1, n + 1)]), **kw)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = os.path.join(d.name, "estado")

    def total(self, teto, ja_usados=0, restante=lambda: 5.0):
        t = LimiteTotal(self.base, teto, restante)
        for k in range(ja_usados):
            t.registrar(AGORA - 1000 - k)
        return t

    def fake(self, n, total, **kw):
        f = provocacoes(n, **kw)
        f.total = total
        return f


class EnvioEOTotal(Base):
    def test_o_pedido_aceito_gasta_uma_vaga_do_total(self):
        t = self.total(5)
        f = self.fake(1, t)
        relato = tick(ENVIA, {}, f.bordas(), AGORA)
        self.assertEqual((relato["enviadas"], t.vagas(AGORA), relato["limite_total"]), (1, 4, 0))

    def test_o_pedido_que_falha_nao_gasta_vaga_nem_na_falha_transitoria_nem_na_permanente(self):
        for erro in (ErroAtento("rede"), ErroEnvioPermanente("recusado")):
            t = LimiteTotal(os.path.join(self.base, type(erro).__name__), 5, lambda: 5.0)
            f = self.fake(1, t)
            f.erros_de_envio = [erro]
            with self.subTest(erro=type(erro).__name__), self.assertRaises(ErroAtento):
                tick(ENVIA, {}, f.bordas(), AGORA)
            self.assertEqual(t.vagas(AGORA), 5)

    def test_o_pedido_acontece_sob_a_trava(self):
        t = self.total(5)
        f = self.fake(1, t)
        achou = []

        def tenta_pegar_a_trava():
            fd = os.open(os.path.join(self.base, NOME_DA_TRAVA), os.O_WRONLY | os.O_CREAT, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                achou.append("livre")
            except BlockingIOError:
                achou.append("presa")
            finally:
                os.close(fd)
        f.ao_enviar = tenta_pegar_a_trava
        tick(ENVIA, {}, f.bordas(), AGORA)
        self.assertEqual(achou, ["presa"])

    def test_trava_ocupada_ate_o_fim_do_prazo_adia_o_envio_e_guarda_a_resposta(self):
        t = self.total(5, restante=lambda: 0.0)
        os.makedirs(self.base, exist_ok=True)
        fd = os.open(os.path.join(self.base, NOME_DA_TRAVA), os.O_WRONLY | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        f = self.fake(1, t)
        estado = {}
        with self.assertRaises(ErroAtento) as ctx:
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertIn("trava", str(ctx.exception))
        self.assertEqual(f.pedidos, [])
        self.assertEqual(estado["decididas"]["m1"]["texto"], "resposta 1")  # guardada para o Tick seguinte
        self.assertEqual(t.vagas(AGORA), 5)


class CorteAntesDaConsulta(Base):
    def test_total_cheio_a_candidata_nem_vai_ao_modelo(self):
        t = self.total(2, ja_usados=2)
        f = self.fake(1, t)
        estado = {}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), f.pedidos), ([], []))
        self.assertEqual((relato["limite_total"], relato["limite"], relato["candidatas"]), (1, 0, 0))
        self.assertEqual([e["motivo"] for e in f.eventos("descartada")], ["limite total"])
        self.assertIn("m1", estado["vistas"])

    def test_vale_o_menor_entre_as_vagas_do_grupo_e_as_do_total(self):
        # o Grupo tem uma vaga (seis menos cinco) e o total tem duas: duas Candidatas, uma cortada pelo Grupo
        t = self.total(5, ja_usados=3)
        f = self.fake(2, t)
        estado = {"envios_hora": [AGORA - 1000 - k for k in range(5)]}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["limite"], relato["limite_total"], len(f.consultas())), (1, 0, 1))
        # o total tem uma vaga e o Grupo tem três: três Candidatas, duas cortadas pelo total
        t2 = LimiteTotal(os.path.join(self.base, "dois"), 5, lambda: 5.0)
        for k in range(4):
            t2.registrar(AGORA - 1000 - k)
        f2 = self.fake(3, t2)
        relato = tick(ENVIA, {"envios_hora": [AGORA - 1000 - k for k in range(3)]}, f2.bordas(), AGORA)
        self.assertEqual((relato["limite"], relato["limite_total"], len(f2.consultas())), (0, 2, 1))
        self.assertEqual(relato["enviadas"], 1)

    def test_a_candidata_cortada_e_resolvida_na_hora_e_a_consulta_que_falha_nao_repete_o_descarte(self):
        t = self.total(5, ja_usados=4)  # uma vaga no total, duas Candidatas: a mais antiga é cortada
        f = self.fake(2, t)
        f.decisao = ErroAtento("modelo fora")
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual([e["id"] for e in f.eventos("descartada")], ["m1"])
        self.assertIn("m1", estado["vistas"])
        self.assertNotIn("m1", estado["a_avaliar"])
        f.registros.clear()
        f.decisao = decisao_para([(2, "resposta 2")])
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.eventos("descartada"), [])  # o corte não se repete
        self.assertEqual((relato["limite_total"], relato["enviadas"]), (0, 1))

    def test_os_dois_limites_cheios_cortam_cada_candidata_uma_vez_so(self):
        # o Grupo tem uma vaga, o total tem uma vaga, duas Candidatas: uma sobra e vai ao modelo
        t = self.total(5, ja_usados=4)
        f = self.fake(2, t)
        estado = {"envios_hora": [AGORA - 1000 - k for k in range(5)]}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["limite"], relato["limite_total"], len(f.consultas())), (1, 0, 1))
        self.assertEqual(relato["enviadas"], 1)

    def test_grupo_em_dry_run_nao_e_cortado_nem_gasta_o_total(self):
        t = self.total(2, ja_usados=2)
        f = self.fake(1, t)
        relato = tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual((relato["limite_total"], relato["candidatas"], len(f.consultas())), (0, 1, 1))
        self.assertEqual((t.vagas(AGORA), f.pedidos), (0, []))

    def test_o_corte_do_grupo_vem_marcado_como_do_grupo_quando_os_dois_estao_cheios(self):
        t = self.total(2, ja_usados=2)
        f = self.fake(1, t)
        estado = {"envios_hora": [AGORA - 1000 - k for k in range(6)]}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["limite"], relato["limite_total"]), (1, 0))
        self.assertEqual([e["motivo"] for e in f.eventos("descartada")], ["limite do Grupo"])


class RespostaDecididaGuardada(Base):
    def test_total_cheio_na_hora_do_reenvio_descarta_a_resposta_e_o_texto_sai_do_estado(self):
        t = self.total(2, ja_usados=2)
        f = Fake([], chegadas=[])
        f.total = t
        estado = {"decididas": {"m1": {"texto": "guardada", "em": AGORA - MIN}},
                  "respondidas": {"m1": {"destino": "decidida", "em_ms": AGORA - MIN}}}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["limite_total"], f.pedidos), (1, []))
        self.assertEqual(estado["decididas"], {})
        self.assertEqual(estado["respondidas"]["m1"]["destino"], "descartada")
        self.assertNotIn("guardada", str(estado))
        self.assertEqual([e["motivo"] for e in f.eventos("descartada")], ["limite total"])

    def test_resposta_velha_e_descartada_por_idade_sem_contar_como_descarte_do_total(self):
        t = self.total(2, ja_usados=2)
        f = Fake([], chegadas=[])
        f.total = t
        estado = {"decididas": {"m1": {"texto": "x", "em": AGORA - 30 * MIN}}}
        relato = tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual((relato["limite_total"], f.pedidos), (0, []))
        self.assertEqual([e["motivo"] for e in f.eventos("descartada")], ["idade"])

    def test_sem_limite_total_nas_bordas_o_tick_e_o_do_ciclo_dois(self):
        f = provocacoes(1)
        relato = tick(ENVIA, {}, f.bordas(), AGORA)
        self.assertEqual((relato["enviadas"], relato["limite_total"]), (1, 0))


class ConferenciaDoWorkspace(Base):
    def test_a_conferencia_vem_antes_de_tudo_e_o_erro_para_o_grupo_sem_tocar_no_malote_nem_no_modelo(self):
        f = provocacoes(1)
        f.erro_de_conferencia = ErroAtento("workspace w1 não é a pasta do Grupo")
        estado = {}
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.chamadas, ["parado", "conferir"])
        self.assertEqual((f.gravacoes, f.consultas(), f.pedidos), ([], [], []))

    def test_parada_vence_a_conferencia(self):
        f = provocacoes(1)
        f.parada = True
        f.erro_de_conferencia = ErroAtento("workspace errado")
        relato = tick(ENVIA, {}, f.bordas(), AGORA)
        self.assertTrue(relato["parado"])
        self.assertNotIn("conferir", f.chamadas)

    def test_sem_erro_a_conferencia_roda_uma_vez_por_tick(self):
        f = provocacoes(1)
        tick(ENVIA, {}, f.bordas(), AGORA)
        self.assertEqual(f.chamadas.count("conferir"), 1)
