"""O filtro de cartão e de passaporte na Resposta: só em Grupo com `anexos` ligado, evento `recusada`, Trilha mascarada."""
import unittest

from auxiliar import AGORA, CFG, ENVIA, Fake, chegada, msg
from atento import plano as pl
from atento.tick import tick

LIGADO = {**CFG, "anexos": ["imagem"]}
MSGS = [msg(1, "a1", "x", 5), msg(2, "a1", "@111 oi", 4)]
PLANO = {"janela": MSGS, "cands": [(MSGS[1], "marcacao")]}
CARTAO_DE_TESTE = "4111 1111 1111 1111"       # número de teste público, passa em Luhn


def luhn_ok(d):
    return pl._luhn(d)


def telefone_que_passa_em_luhn():
    """Um telefone brasileiro com 55 (13 dígitos) que, por azar, passa em Luhn: o filtro não pode recusá-lo."""
    for n in range(10 ** 8):
        d = f"55659{n:08d}"
        if luhn_ok(d):
            return f"+{d[:2]} {d[2:4]} {d[4:9]}-{d[9:]}", d


def validar(cfg, texto):
    ok, rec = pl.validar(cfg, PLANO, {"respostas": [{"ref": 2, "texto": texto, "base": "conversa", "motivo": "x"}],
                                      "silencio": []})
    return [t for _, t in ok], rec


class Cartao(unittest.TestCase):
    def test_cartao_que_passa_em_luhn_e_recusado_com_separadores_ou_sem(self):
        for texto in (f"o cartão é {CARTAO_DE_TESTE}", "4111111111111111", "4111-1111-1111-1111 ok"):
            ok, rec = validar(LIGADO, texto)
            self.assertEqual((ok, [m for _, m in rec]), ([], ["parece cartão"]), texto)

    def test_cartoes_de_teste_de_13_15_e_19_digitos_tambem(self):
        dezenove = next(f"6759{n:015d}" for n in range(10 ** 6) if luhn_ok(f"6759{n:015d}"))
        for numero in ("4222222222222", "378282246310005", dezenove):  # os dois primeiros são números de teste públicos
            self.assertTrue(luhn_ok(numero), numero)
            self.assertEqual([m for _, m in validar(LIGADO, f"é {numero}")[1]], ["parece cartão"], numero)

    def test_numero_internacional_com_mais_nao_e_cartao_mesmo_passando_em_luhn(self):
        d = next(f"49{n:012d}" for n in range(10 ** 6) if luhn_ok(f"49{n:012d}"))  # 14 dígitos, DDI 49
        self.assertEqual(validar(LIGADO, f"fale com +{d}")[1], [])
        self.assertEqual([m for _, m in validar(LIGADO, f"fale com {d}")[1]], ["parece cartão"])

    def test_cartao_com_validade_codigo_ou_outro_numero_colado_e_recusado(self):
        for texto in (f"{CARTAO_DE_TESTE} 12/28", f"{CARTAO_DE_TESTE} 123", f"{CARTAO_DE_TESTE} 12/28 123",
                      f"pedido 98765 {CARTAO_DE_TESTE}", f"4111.1111.1111.1111", "4111  1111  1111  1111",
                      "4111\u20131111\u20131111\u20131111", "4111-1111-1111-1111-12"):
            self.assertEqual([m for _, m in validar(LIGADO, texto)[1]], ["parece cartão"], texto)

    def test_a_mascara_cobre_o_cartao_com_validade_e_nao_deixa_digitos(self):
        for texto in (f"{CARTAO_DE_TESTE} 12/28", f"98765 {CARTAO_DE_TESTE} 123"):
            mascarado = pl.mascarar(LIGADO, texto)
            self.assertNotIn("4111", mascarado)
            self.assertIn("[cartão]", mascarado)

    def test_sequencias_longas_de_numeros_nao_custam_tempo(self):
        import time
        ini = time.monotonic()
        for texto in ("1 " * 100000, "12345 " * 40000, "1-" * 60000 + "x", "9" * 200000):  # a mensagem do grupo é longa
            pl.dado_de_documento(LIGADO, texto)
            pl.mascarar(LIGADO, texto)
        self.assertLess(time.monotonic() - ini, 8)

    def test_grupos_longos_que_somam_um_numero_que_passa_em_luhn_nao_sao_cartao(self):
        d = next(f"{n:08d}12345678" for n in range(10 ** 5) if luhn_ok(f"{n:08d}12345678"))
        self.assertTrue(luhn_ok(d))
        self.assertEqual(validar(LIGADO, f"código {d[:8]} {d[8:]}")[1], [])  # dois grupos de 8: não é 4-4-4-4

    def test_mais_de_seis_grupos_nao_formam_cartao_mesmo_passando_em_luhn(self):
        d = next(f"{n:013d}" for n in range(10 ** 6) if luhn_ok(f"{n:013d}"))
        self.assertEqual(validar(LIGADO, "dígitos " + " ".join(d))[1], [])      # 13 grupos de 1 dígito
        self.assertEqual([m for _, m in validar(LIGADO, f"{CARTAO_DE_TESTE} 12 34")[1]], ["parece cartão"])

    def test_a_mascara_une_cortes_que_se_sobrepoem_e_nao_deixa_digito_de_cartao(self):
        achado = None
        for x in range(1000):
            texto = f"{CARTAO_DE_TESTE} {x:02d} {x * 7 % 100:02d}"
            cortes = pl._cartoes(texto)
            if len(cortes) >= 2 and cortes[0][1] > cortes[1][0]:
                achado = texto
                break
        self.assertIsNotNone(achado, "a busca não achou dois cortes que se sobrepõem")
        mascarado = pl.mascarar(LIGADO, achado)
        self.assertNotRegex(mascarado, r"\d{4}")

    def test_digitos_que_nao_passam_em_luhn_nao_sao_cartao(self):
        self.assertEqual(validar(LIGADO, "pedido 4111 1111 1111 1112")[1], [])

    def test_telefone_com_55_que_passa_em_luhn_nao_e_recusado(self):
        formatado, digitos = telefone_que_passa_em_luhn()
        self.assertTrue(luhn_ok(digitos))
        for texto in (f"ligue {formatado}", f"ligue {digitos}"):
            self.assertEqual(validar(LIGADO, texto)[1], [], texto)

    def test_telefone_comum_codigo_de_voo_e_data_passam(self):
        for texto in ("ligue 65 99999-8888", "voo LA3456 às 10h", "dia 31/12/2026", "são 12345 reais"):
            self.assertEqual(validar(LIGADO, texto)[1], [], texto)


class Passaporte(unittest.TestCase):
    def test_passaporte_por_formato_e_recusado(self):
        for texto in ("passaporte AB1234567", "o número é X123456", "FG12345678."):
            self.assertEqual([m for _, m in validar(LIGADO, texto)[1]], ["parece passaporte"], texto)

    def test_formatos_proximos_nao_sao_passaporte(self):
        for texto in ("ab1234567 minúsculo", "ABC1234567", "A12345", "A123456789", "reserva ZZ-123456"):
            self.assertEqual(validar(LIGADO, texto)[1], [], texto)


class AlcanceEMascara(unittest.TestCase):
    def test_sem_anexos_ligado_a_resposta_sai_como_na_v014(self):
        for texto in (f"cartão {CARTAO_DE_TESTE}", "passaporte AB1234567"):
            ok, rec = validar(CFG, texto)
            self.assertEqual((ok, rec), ([texto], []))
            self.assertEqual(validar({**CFG, "anexos": []}, texto)[1], [])

    def test_o_cpf_continua_recusado_com_ou_sem_anexos(self):
        self.assertEqual([m for _, m in validar(CFG, "cpf 123.456.789-09")[1]], ["parece CPF"])
        self.assertEqual([m for _, m in validar(LIGADO, "cpf 123.456.789-09")[1]], ["parece CPF"])

    def test_a_mascara_da_trilha_so_age_com_anexos_ligado(self):
        texto = f"cartão {CARTAO_DE_TESTE} e AB1234567 e 123.456.789-09"
        self.assertEqual(pl.mascarar(LIGADO, texto), "cartão [cartão] e [passaporte] e [cpf]")
        self.assertEqual(pl.mascarar(CFG, texto), f"cartão {CARTAO_DE_TESTE} e AB1234567 e [cpf]")

    def test_no_tick_a_resposta_recusada_vira_evento_recusada_e_o_motivo_do_silencio_sai_mascarado(self):
        decisao = {"respostas": [{"ref": 1, "texto": f"seu cartão é {CARTAO_DE_TESTE}", "base": "conversa",
                                  "motivo": "x"}], "silencio": []}
        f = Fake([msg(1, "a1", "@111 qual meu cartão?", 2)], chegadas=[chegada(1)], decisao=decisao)
        tick({**ENVIA, "anexos": ["imagem"]}, {}, f.bordas(), AGORA)
        self.assertEqual([(e["motivo"]) for e in f.eventos("recusada")], ["parece cartão"])
        self.assertEqual(f.envios, [])
        g = Fake([msg(1, "a1", f"@111 meu AB1234567 e {CARTAO_DE_TESTE}", 2)], chegadas=[chegada(1)],
                 decisao={"respostas": [], "silencio": [{"ref": 1, "motivo": f"o cartão {CARTAO_DE_TESTE} é pessoal"}]})
        tick({**CFG, "anexos": ["imagem"]}, {}, g.bordas(), AGORA)
        for e in g.eventos("silencio"):
            self.assertNotIn(CARTAO_DE_TESTE, e["motivo"])
            self.assertNotIn("AB1234567", e["pergunta"])
        self.assertTrue(g.eventos("silencio"))

    def test_o_exemplo_de_regras_traz_as_duas_frases(self):
        import os
        with open(os.path.join(os.path.dirname(__file__), "..", "exemplos", "regras-modelo.txt")) as f:
            regras = f.read()
        self.assertIn("não o repita", regras)
        self.assertIn("confirme com a pessoa", regras)


if __name__ == "__main__":
    unittest.main()
