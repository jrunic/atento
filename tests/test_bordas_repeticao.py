"""As bordas reais da repetição de um dia, contra o malote e o Paseo falsos."""
import json
import os
import tempfile
import unittest
from unittest import mock

from atento import bordas
from atento.bordas import Prazo, Reais, ReaisRepeticao
from atento.erros import ErroAtento
from auxiliar import CFG

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "bin")
INI = 1_000_008_000_000  # 09/09/2001 04:00:00Z
CFG_REAL = {**CFG, "conversa_id": "c1", "provider": "prov", "modelo": "mod", "workspace": "wks_1", "modo": "modo",
            "espera_do_modelo_s": 5, "ambiente": {}}


def mensagens(n):
    return [{"id": f"m{i}", "autorId": "a1", "conteudo": f"texto {i}", "direcao": "recebida",
             "ocorridaEm": INI + i * 1000, "citacao": None} for i in range(n)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.log, self.arquivo, self.decisao = (os.path.join(t, n) for n in ("log", "msgs.json", "decisao.json"))
        open(self.log, "w").close()
        with open(self.decisao, "w") as f:
            json.dump({"respostas": [], "silencio": []}, f)
        self.env = mock.patch.dict(os.environ, {"PATH": BIN + os.pathsep + os.environ["PATH"], "STUB_LOG": self.log,
                                                "STUB_MENSAGENS": self.arquivo, "STUB_DECISAO": self.decisao})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def serve(self, msgs):
        with open(self.arquivo, "w") as f:
            json.dump({"mensagens": msgs}, f)

    def chamadas(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def borda(self, classe=ReaisRepeticao):
        return classe(CFG_REAL, {}, Prazo(60), INI)


class LeituraDoDia(Base):
    def test_le_o_dia_inteiro_em_paginas_cronologicas_e_com_instante_completo(self):
        self.serve(mensagens(5) + [{**mensagens(1)[0], "id": "fora", "ocorridaEm": INI + 3_600_000}])
        with mock.patch.object(bordas, "LIMITE_PAGINA_DIA", 2):
            lidas = self.borda().dia(INI, INI + 10_000)
        self.assertEqual([m["id"] for m in lidas], [f"m{i}" for i in range(5)])  # o de fora do intervalo não vem
        c = [x for x in self.chamadas() if x.startswith("malote mensagens")]
        self.assertEqual(len(c), 3)
        for x in c:
            self.assertIn("--ordem cronologica", x)  # toda página, não só a primeira
            self.assertIn("--desde 2001-09-09T04:00:00Z --ate 2001-09-09T04:00:10Z", x)
        self.assertNotIn("--antes", c[0])
        self.assertIn("--antes", c[1])
        self.assertIn("--antes", c[2])

    def test_total_multiplo_da_pagina_faz_uma_leitura_final_vazia(self):
        self.serve(mensagens(4))
        with mock.patch.object(bordas, "LIMITE_PAGINA_DIA", 2):
            lidas = self.borda().dia(INI, INI + 10_000)
        self.assertEqual(len(lidas), 4)
        self.assertEqual(len([x for x in self.chamadas() if x.startswith("malote mensagens")]), 3)

    def test_leitura_que_nao_chega_ao_fim_aborta(self):
        self.serve(mensagens(6))
        with mock.patch.object(bordas, "LIMITE_PAGINA_DIA", 1), mock.patch.object(bordas, "MAX_PAGINAS_DIA", 3):
            with self.assertRaises(ErroAtento) as c:
                self.borda().dia(INI, INI + 10_000)
        self.assertIn("não chegou ao fim", str(c.exception))

    def test_o_texto_vigente_da_edicao_vale(self):
        msgs = mensagens(1)
        msgs[0]["textoAtual"] = "texto editado"
        self.serve(msgs)
        self.assertEqual(self.borda().dia(INI, INI + 10_000)[0]["conteudo"], "texto editado")

    def test_erro_do_malote_nao_leva_o_texto_da_saida(self):
        self.serve(mensagens(1))
        with mock.patch.dict(os.environ, {"STUB_MENSAGENS_ERRO": "texto secreto da mensagem"}):
            with self.assertRaises(ErroAtento) as c:
                self.borda().dia(INI, INI + 10_000)
        self.assertNotIn("secreto", str(c.exception))


class Rotulo(Base):
    def test_a_repeticao_consulta_e_arquiva_so_com_o_rotulo_dela(self):
        with mock.patch.dict(os.environ, {"STUB_AGENTES_ATENTO": "agente-do-tick",
                                          "STUB_AGENTES_REPETICAO": "agente-da-repeticao"}):
            b = self.borda()
            b.consultar("pedido", {})
            b.arquivar()
        c = self.chamadas()
        run = [x for x in c if x.startswith("paseo run")][0]
        self.assertIn("--label atento-repeticao=grupo-teste", run)
        self.assertIn("paseo ls -g --background --label atento-repeticao=grupo-teste -q", "\n".join(c))
        arquivados = [x for x in c if "agent archive" in x]
        self.assertEqual(len(arquivados), 1)
        self.assertIn("agente-da-repeticao", arquivados[0])
        self.assertNotIn("agente-do-tick", "\n".join(c))

    def test_o_tick_continua_com_o_rotulo_dele_e_nao_toca_nos_da_repeticao(self):
        with mock.patch.dict(os.environ, {"STUB_AGENTES_ATENTO": "agente-do-tick",
                                          "STUB_AGENTES_REPETICAO": "agente-da-repeticao"}):
            b = self.borda(Reais)
            b.consultar("pedido", {})
            b.arquivar()
        c = "\n".join(self.chamadas())
        self.assertIn("--label atento=grupo-teste", c)
        self.assertIn("agente-do-tick", c)
        self.assertNotIn("agente-da-repeticao", c)

    def test_a_repeticao_nao_tem_como_enviar_nem_ler_o_diario(self):
        b = self.borda()
        for nome in ("enviar", "confirmar", "diario", "ponto_de_partida", "janela"):
            self.assertFalse(hasattr(b, nome), nome)


if __name__ == "__main__":
    unittest.main()
