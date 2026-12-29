"""O teto de consultas por mensagem. A edição não zera o contador, e a nova tentativa depois de falha conta."""
import os
import tempfile
import unittest

from auxiliar import AGORA, CFG, ENVIA, MIN, Fake, chegada, decisao_para, msg
from atento import configuracao as cf
from atento.erros import ErroAtento
from atento.tick import tick

PROVOCACAO = "@111 oi"


def fake(tipo="edicao", decisao=None, i=1):
    return Fake([msg(i, "a1", PROVOCACAO, 2)], chegadas=[chegada(i, tipo)],
                decisao=decisao if decisao is not None else {"respostas": [], "silencio": []})


def sem_chegada(decisao):
    return Fake([msg(1, "a1", PROVOCACAO, 2)], chegadas=[], decisao=decisao)


class Teto(unittest.TestCase):
    def test_mensagem_editada_cinco_vezes_gera_tres_consultas_e_tres_descartes_pelo_teto(self):
        estado, consultas, descartes = {}, 0, []
        for n in range(6):  # a mensagem original e cinco edições
            f = fake("mensagem" if n == 0 else "edicao")
            tick(CFG, estado, f.bordas(), AGORA)
            consultas += len(f.consultas())
            descartes += [e["motivo"] for e in f.eventos("descartada")]
        self.assertEqual(consultas, 3)
        self.assertEqual(descartes, ["teto de consultas"] * 3)
        self.assertEqual(estado["consultas"], {"m1": 3})  # a edição não zerou o contador

    def test_o_teto_e_o_da_configuracao(self):
        estado, consultas = {}, 0
        for n in range(6):
            f = fake("mensagem" if n == 0 else "edicao")
            tick({**CFG, "max_consultas_por_mensagem": 1}, estado, f.bordas(), AGORA)
            consultas += len(f.consultas())
        self.assertEqual(consultas, 1)

    def test_nova_tentativa_depois_de_falha_conta_mesmo_com_edicao_no_meio(self):
        # falha, falha, edição, falha, novo Tick sem edição: com teto 3 a quarta consulta não sai
        estado, consultas = {}, 0
        for tipo in ("mensagem", None, "edicao", None):
            f = fake(tipo, ErroAtento("paseo run saiu 1")) if tipo else sem_chegada(ErroAtento("paseo run saiu 1"))
            try:
                tick(CFG, estado, f.bordas(), AGORA)
            except ErroAtento:
                pass
            consultas += len(f.consultas())
        self.assertEqual(consultas, 3)

    def test_o_contador_sai_com_a_mensagem_que_deixou_a_janela(self):
        estado = {"consultas": {"m1": 3, "m9": 1}, "vistas": ["m9"], "a_avaliar": ["m1"]}
        f = Fake([msg(1, "a1", PROVOCACAO, 2)], chegadas=[], decisao={"respostas": [], "silencio": []})
        tick(CFG, estado, f.bordas(), AGORA)  # o m9 não está mais na janela lida
        self.assertNotIn("m9", estado.get("consultas", {}))

    def test_edicao_alem_do_teto_nao_apaga_a_resposta_decidida(self):
        estado = {"vistas": ["m1"], "consultas": {"m1": 3},
                  "decididas": {"m1": {"texto": "resposta velha", "em": AGORA - MIN}},
                  "respondidas": {"m1": {"destino": "decidida", "em_ms": AGORA - MIN}}}
        f = fake("edicao", decisao_para([(1, "resposta nova")]))
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5")]
        with self.assertRaises(ErroAtento):
            tick(ENVIA, estado, f.bordas(), AGORA)
        self.assertEqual(f.consultas(), [])
        self.assertEqual(f.eventos("resposta_trocada"), [])
        self.assertEqual(estado["decididas"]["m1"]["texto"], "resposta velha")
        self.assertEqual([e["motivo"] for e in f.eventos("edicao_ignorada")], ["teto de consultas"])


class OutrosCaminhos(unittest.TestCase):
    def test_outra_mensagem_entre_duas_edicoes_nao_zera_o_contador(self):
        estado = {}
        passos = [("m1", "mensagem"), ("m1", "edicao"), ("m2", "mensagem"), ("m1", "edicao"), ("m1", "edicao"),
                  ("m1", "edicao")]
        for i, tipo in passos:
            f = Fake([msg(1, "a1", PROVOCACAO, 3), msg(2, "a2", "@111 e eu?", 2)],
                     chegadas=[{"tipo": tipo, "mensagemId": i}], decisao={"respostas": [], "silencio": []})
            tick(CFG, estado, f.bordas(), AGORA)
        self.assertEqual(estado["consultas"], {"m1": 3, "m2": 1})

    def test_teto_um_na_edicao_da_resposta_decidida_e_o_relato_conta_a_edicao_ignorada(self):
        estado = {"vistas": ["m1"], "consultas": {"m1": 1},
                  "decididas": {"m1": {"texto": "resposta velha", "em": AGORA - MIN}},
                  "respondidas": {"m1": {"destino": "decidida", "em_ms": AGORA - MIN}}}
        f = fake("edicao", decisao_para([(1, "resposta nova")]))
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5")]
        with self.assertRaises(ErroAtento):
            tick({**ENVIA, "max_consultas_por_mensagem": 1}, estado, f.bordas(), AGORA)
        self.assertEqual((f.consultas(), f.eventos("resposta_trocada")), ([], []))
        self.assertEqual(estado["decididas"]["m1"]["texto"], "resposta velha")

    def test_com_o_teto_alto_a_edicao_da_resposta_decidida_ainda_troca_a_resposta(self):
        estado = {"vistas": ["m1"], "consultas": {"m1": 3},
                  "decididas": {"m1": {"texto": "resposta velha", "em": AGORA - MIN}},
                  "respondidas": {"m1": {"destino": "decidida", "em_ms": AGORA - MIN}}}
        f = fake("edicao", decisao_para([(1, "resposta nova")]))
        f.erros_de_envio = [ErroAtento("malote enviar saiu 5"), None]
        with self.assertRaises(ErroAtento):
            tick({**ENVIA, "max_consultas_por_mensagem": 4}, estado, f.bordas(), AGORA)
        self.assertEqual([e["id"] for e in f.eventos("resposta_trocada")], ["m1"])

    def test_falha_ao_ler_os_nomes_nao_gasta_tentativa_nem_consulta(self):
        import dataclasses
        estado = {}
        f = fake("mensagem")

        def sem_nomes():
            raise ErroAtento("participantes saiu 1")
        with self.assertRaises(ErroAtento):
            tick(CFG, estado, dataclasses.replace(f.bordas(), nomes=sem_nomes), AGORA)
        self.assertEqual((f.consultas(), estado.get("consultas", {}), estado.get("tentativas", {})), ([], {}, {}))


class Configuracao(unittest.TestCase):
    def carregar(self, extra):
        base = os.path.join(os.path.dirname(__file__), "..", "exemplos", "grupo.toml")
        with open(base) as g:
            texto = g.read()
        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, "g.toml")
            with open(c, "w") as f:
                f.write(extra + "\n" + texto)
            return cf.carregar_configuracao(c)

    def test_padrao_e_tres(self):
        self.assertEqual(self.carregar("")["max_consultas_por_mensagem"], 3)

    def test_valor_valido_e_aceito(self):
        self.assertEqual(self.carregar("max_consultas_por_mensagem = 20")["max_consultas_por_mensagem"], 20)

    def test_tipo_ou_faixa_errados_abortam_o_grupo(self):
        for ruim in ('"3"', "0", "21", "true", "2.5"):
            with self.assertRaises(ErroAtento, msg=ruim):
                self.carregar(f"max_consultas_por_mensagem = {ruim}")


if __name__ == "__main__":
    unittest.main()
