"""Os anexos no Tick: preparar antes de gravar a tentativa, reconferir a Parada, janela, retentativa sem arquivos e limpeza."""
import contextlib
import io
import json
import unittest

from auxiliar import AGORA, CFG, Fake, chegada, decisao_para, msg
from atento.erros import ErroAtento
from atento.tick import tick

LIGADO = {**CFG, "anexos": ["imagem", "pdf"]}
SEGREDO = "SEGREDO-DO-PDF-12345"


def mensagens():
    foto = {**msg(1, "a1", "", 4), "anexos": [{"id": "x1", "tipo": "image", "presenca": "presente", "tamanho": 10}]}
    return [foto, msg(2, "a1", "@111 o que é isso?", 2)]


def preparo(imagens=True, texto=False, omitido=False):
    p = {"imagens": [], "textos": [], "omitidos": []}
    if imagens:
        p["imagens"].append({"id": "x1", "mensagemId": "m1", "para": ["m2"], "pagina": None, "caminho": "/x/anexo-1.png"})
    if texto:
        p["textos"].append({"id": "x2", "mensagemId": "m1", "para": ["m2"], "texto": SEGREDO,
                            "paginas": {"de": 1, "ate": 1, "total": 1}, "cortado": False})
    if omitido:
        p["omitidos"].append({"id": "x3", "mensagemId": "m1", "para": ["m2"], "motivo": "não chegou"})
    return p


def cenario(prep, decisao=None, msgs=None, cfg=LIGADO):
    f = Fake(msgs or mensagens(), chegadas=[chegada(2)], decisao=decisao or decisao_para([(2, "é um gráfico")]))
    f.preparo = prep
    relato = tick(cfg, {}, f.bordas(), AGORA)
    return f, relato


class Preparo(unittest.TestCase):
    def test_o_preparo_vem_antes_de_gravar_a_tentativa_e_a_imagem_vai_a_consulta(self):
        f, _ = cenario(preparo())
        antes = [c for c in f.chamadas if isinstance(c, tuple) and c[0] == "anexos"][0][1]
        self.assertTrue(all("tentativas" not in g or not g["tentativas"] for g in f.gravacoes[:antes]))
        self.assertEqual(f.imagens_recebidas, [["/x/anexo-1.png"]])
        self.assertIn("imagem 1: enviada em [1]; vale para [2]", f.consultas()[0][1])

    def test_a_mensagem_do_anexo_entra_na_janela_mesmo_fora_das_ultimas_max_msgs(self):
        msgs = [{**msg(1, "a1", "", 9), "anexos": [{"id": "x1", "tipo": "image", "presenca": "presente", "tamanho": 1}]}]
        msgs += [msg(i, "a2", f"conversa {i}", 8 - i / 10) for i in range(3, 9)]
        msgs.append(msg(20, "a1", "@111 e isso?", 2))
        f, _ = cenario(preparo(), decisao_para([(8, "resposta")]), msgs, cfg={**LIGADO, "max_msgs": 3})
        pedido = f.consultas()[0][1]
        self.assertIn("imagem 1: enviada em [1]; vale para [", pedido)  # a mensagem do anexo está na janela, ref 1

    def test_sem_anexos_ligado_a_borda_nem_e_chamada_e_nada_vai_a_consulta(self):
        f, _ = cenario(preparo(), cfg=CFG)
        self.assertEqual([c for c in f.chamadas if isinstance(c, tuple) and c[0] == "anexos"], [])
        self.assertEqual(f.imagens_recebidas, [[]])
        self.assertNotIn("Arquivos enviados", f.consultas()[0][1])

    def test_ligado_mas_sem_nada_a_entregar_o_pedido_nao_ganha_secao(self):
        f, _ = cenario({"imagens": [], "textos": [], "omitidos": []})
        self.assertNotIn("Arquivos enviados", f.consultas()[0][1])

    def test_o_que_nao_foi_entregue_chega_ao_modelo(self):
        f, _ = cenario(preparo(imagens=False, omitido=True))
        self.assertIn("Não entregue: um arquivo enviado em [1], que vale para [2]: não chegou.", f.consultas()[0][1])

    def test_cada_anexo_omitido_vira_evento_na_trilha_so_com_id_motivo_e_candidatas(self):
        p = preparo(imagens=False, omitido=True)
        p["omitidos"].append({"id": None, "mensagemId": "m1", "para": ["m2"], "motivo": "identificador inválido"})
        f, _ = cenario(p)
        self.assertEqual([(e["id"], e["motivo"], e["para"]) for e in f.eventos("anexo_omitido")],
                         [("x3", "não chegou", ["m2"]), (None, "identificador inválido", ["m2"])])
        for e in f.eventos("anexo_omitido"):
            self.assertEqual(set(e), {"evento", "id", "motivo", "para"})

    def test_sem_omitidos_nao_ha_evento(self):
        f, _ = cenario(preparo())
        self.assertEqual(f.eventos("anexo_omitido"), [])

    def test_falha_do_preparo_nao_derruba_o_tick_e_o_pedido_avisa(self):
        f, relato = cenario(RuntimeError("segredo do erro"))
        self.assertEqual(len(f.consultas()), 1)
        self.assertIn("não puderam ser entregues agora", f.consultas()[0][1])
        self.assertEqual(f.imagens_recebidas, [[]])
        self.assertNotIn("segredo", repr(f.registros) + repr(relato))


class Parada(unittest.TestCase):
    def test_parada_que_chega_durante_o_preparo_nao_consulta_e_limpa(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=decisao_para([(2, "x")]))
        f.preparo = preparo()
        f.ao_anexos = lambda: setattr(f, "parada", True)
        tick(LIGADO, {}, f.bordas(), AGORA)
        self.assertEqual(f.consultas(), [])
        self.assertGreaterEqual(f.limpezas, 1)


class Retentativa(unittest.TestCase):
    def test_consulta_com_imagem_que_falha_e_repetida_sem_arquivos_com_o_aviso(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=decisao_para([(2, "não consegui abrir")]))
        f.preparo = preparo()
        f.erro_com_imagens = ErroAtento("paseo run saiu 1")
        tick(LIGADO, {}, f.bordas(), AGORA)
        self.assertEqual(f.imagens_recebidas, [["/x/anexo-1.png"], []])
        self.assertNotIn("não puderam", f.consultas()[0][1])
        self.assertIn("não puderam ser entregues agora", f.consultas()[1][1])
        self.assertEqual([e["texto"] for e in f.eventos("resposta")], ["não consegui abrir"])

    def ordem(self, f):
        return [c if isinstance(c, str) else c[0] for c in f.chamadas
                if c in ("limpar", "arquivar") or (isinstance(c, tuple) and c[0] == "consultar")]

    def test_o_agente_da_primeira_consulta_e_arquivado_antes_de_a_marca_sair(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=decisao_para([(2, "x")]))
        f.preparo = preparo()
        f.erro_com_imagens = ErroAtento("paseo run estourou o tempo")
        tick(LIGADO, {}, f.bordas(), AGORA)
        ordem = self.ordem(f)
        primeira = ordem.index("consultar")
        self.assertEqual(ordem[primeira:primeira + 4], ["consultar", "arquivar", "limpar", "consultar"])
        self.assertEqual(f.marcas_mantidas[-2:], [False, False])

    def test_se_o_agente_nao_foi_recolhido_a_marca_fica_na_retentativa_e_no_fim(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("paseo run estourou o tempo"))
        f.preparo = preparo()
        f.arquivar_resultado = False  # o Paseo recusou arquivar: um agente pode estar vivo com o arquivo
        with self.assertRaises(ErroAtento):
            tick(LIGADO, {}, f.bordas(), AGORA)
        self.assertEqual(len(f.consultas()), 2)
        self.assertEqual(f.marcas_mantidas, [True, True, True])  # no início do Tick, na retentativa e no fim

    def test_arquivar_que_levanta_tambem_mantem_a_marca(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("falhou"))
        f.preparo = preparo()
        f.arquivar_resultado = None
        f.erro_com_imagens = ErroAtento("recusada")
        original = f._arquivar
        chamadas = []

        def arquivar_que_falha_depois_do_inicio():
            chamadas.append(1)
            if len(chamadas) > 1:
                raise ErroAtento("paseo ls estourou o tempo")
            return original()
        bordas = f.bordas()
        import dataclasses
        bordas = dataclasses.replace(bordas, arquivar=arquivar_que_falha_depois_do_inicio)
        with self.assertRaises(ErroAtento):
            tick(LIGADO, {}, bordas, AGORA)
        self.assertTrue(f.marcas_mantidas[-1])

    def test_se_a_segunda_tentativa_tambem_falha_o_erro_sobe_como_antes(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("paseo run saiu 1"))
        f.preparo = preparo()
        with self.assertRaises(ErroAtento):
            tick(LIGADO, {}, f.bordas(), AGORA)
        self.assertEqual(len(f.consultas()), 2)

    def test_so_texto_de_pdf_tambem_tem_segunda_tentativa_sem_arquivos(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("paseo run não rodou (OSError)"))
        f.preparo = preparo(imagens=False, texto=True)
        with self.assertRaises(ErroAtento):
            tick(LIGADO, {}, f.bordas(), AGORA)
        self.assertEqual(len(f.consultas()), 2)
        self.assertNotIn(SEGREDO, f.consultas()[1][1])
        self.assertIn("não puderam ser entregues agora", f.consultas()[1][1])

    def test_a_segunda_tentativa_conta_no_teto_de_consultas_e_o_evento_diz_por_que_repetiu(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=decisao_para([(2, "x")]))
        f.preparo = preparo()
        f.erro_com_imagens = ErroAtento("paseo run saiu 1")
        estado = {}
        tick(LIGADO, estado, f.bordas(), AGORA)
        self.assertEqual(estado["consultas"]["m2"], 2)
        self.assertEqual([e["motivo"] for e in f.eventos("consulta_repetida_sem_arquivos")], ["paseo run saiu 1"])

    def test_sem_arquivo_a_falha_da_consulta_nao_tem_segunda_tentativa(self):
        f = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("paseo run saiu 1"))
        with self.assertRaises(ErroAtento):
            tick(CFG, {}, f.bordas(), AGORA)
        self.assertEqual(len(f.consultas()), 1)


class Limpeza(unittest.TestCase):
    def test_a_limpeza_roda_depois_da_consulta_e_tambem_na_falha(self):
        f, _ = cenario(preparo())
        self.assertGreaterEqual(f.limpezas, 2)  # uma no início do Tick (o que um Tick morto deixou) e uma no fim
        g = Fake(mensagens(), chegadas=[chegada(2)], decisao=ErroAtento("falhou"))
        g.preparo = preparo(imagens=False, texto=True)
        with self.assertRaises(ErroAtento):
            tick(LIGADO, {}, g.bordas(), AGORA)
        self.assertGreaterEqual(g.limpezas, 2)
        self.assertEqual(g.chamadas.count("limpar"), g.limpezas)

    def test_falha_ao_registrar_ou_ao_gravar_entre_o_preparo_e_a_consulta_ainda_limpa(self):
        import dataclasses
        for onde in ("registrar", "gravar"):
            f = Fake(mensagens(), chegadas=[chegada(2)], decisao=decisao_para([(2, "x")]))
            f.preparo = preparo(omitido=True)
            antes = f.limpezas
            bordas = f.bordas()
            chamadas = []
            real = getattr(bordas, onde)

            def quebra(*a, _real=real, _onde=onde, **k):
                chamadas.append(1)
                if (_onde == "registrar" and a and isinstance(a[0], dict) and a[0].get("evento") == "anexo_omitido") or \
                        (_onde == "gravar" and len(chamadas) >= 3):
                    raise OSError("disco cheio")
                return _real(*a, **k)
            with self.assertRaises(OSError):
                tick(LIGADO, {}, dataclasses.replace(bordas, **{onde: quebra}), AGORA)
            self.assertGreater(f.limpezas, antes + 0, onde)
            self.assertTrue(f.limpezas >= 2, onde)

    def test_falha_do_preparo_deixa_evento_so_com_o_tipo_do_erro(self):
        f, _ = cenario(RuntimeError("caminho relativo/segredo"))
        self.assertEqual([e["motivo"] for e in f.eventos("anexos_falhou")], ["RuntimeError"])
        self.assertNotIn("segredo", repr(f.registros))

    def test_o_trecho_do_pdf_nao_aparece_em_estado_trilha_nem_saida_quando_a_resposta_nao_o_repete(self):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            f, relato = cenario(preparo(imagens=False, texto=True), decisao_para([(2, "é um comprovante")]))
        self.assertIn(SEGREDO, f.consultas()[0][1])  # o modelo recebe
        tudo = json.dumps([f.gravacoes, f.registros, relato], default=str) + saida.getvalue() + erro.getvalue()
        self.assertNotIn(SEGREDO, tudo)



class Orcamento(unittest.TestCase):
    def test_o_orcamento_reserva_o_tempo_do_modelo_e_o_do_fim_do_tick(self):
        from atento import bordas as b
        from atento import configuracao as cf
        cfg = {**cf.PADROES}  # espera do modelo 40 s, folga da chamada 15 s, fim do Tick 15 s: reserva de 70 s
        self.assertEqual(b.orcamento_dos_anexos(cfg, 100), 30)
        self.assertEqual(b.orcamento_dos_anexos(cfg, 80), 10)
        self.assertEqual(b.orcamento_dos_anexos(cfg, 70), 0)
        self.assertEqual(b.orcamento_dos_anexos(cfg, 20), 0)
        self.assertEqual(b.orcamento_dos_anexos({**cfg, "anexo_orcamento_s": 5}, 100), 5)

    def test_sem_orcamento_os_arquivos_sao_omitidos_com_o_motivo_e_nada_e_baixado(self):
        import os
        import tempfile
        from atento import bordas as b
        from atento import configuracao as cf
        with tempfile.TemporaryDirectory() as d:
            cfg = {**cf.PADROES, **{k: v for k, v in CFG.items() if k not in cf.PADROES}, "anexos": ["imagem"],
                   "nome": "g", "pasta": d, "conversa_id": "c1"}
            os.environ["ATENTO_HOME"] = d
            try:
                reais = b.Reais(cfg, {}, b.Prazo(30), 0)  # sobram ~30 s: menos que a reserva de 70 s
                reais.midia = lambda *a: self.fail("não podia baixar")
                msgs = mensagens()
                feito = reais.anexos({"cands": [(msgs[1], "marcacao")], "janela": msgs}, msgs)
            finally:
                os.environ.pop("ATENTO_HOME")
            self.assertEqual((feito["imagens"], feito["textos"]), ([], []))
            self.assertEqual([o["motivo"] for o in feito["omitidos"]], ["tempo esgotado"])
            self.assertFalse(os.path.exists(os.path.join(d, ".atento-anexos-em-consulta")))


if __name__ == "__main__":
    unittest.main()

