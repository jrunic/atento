"""Baixar e converter os anexos: com os falsos do poppler (comportamento) e com o poppler de verdade (os limites)."""
import os
import shutil
import tempfile
import unittest

import arquivos_de_prova as ap
from atento import anexos as an
from atento import configuracao as cf
from atento import conversao as cv

BIN = os.path.join(os.path.dirname(__file__), "fixtures", "bin")
CFG = {**cf.PADROES, "anexos": ["imagem", "pdf"], "max_anexos": 3}


def unidade(i, para=("m9",)):
    return {"id": f"x{i}", "tipo": "document", "tamanho": 1000, "mensagemId": f"m{i}", "autorId": "a1",
            "ocorridaEm": 0, "para": list(para)}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pasta = os.path.join(self.tmp.name, "anexos")
        self.log = os.path.join(self.tmp.name, "chamadas.log")
        open(self.log, "w").close()
        self.salvos = {k: os.environ.get(k) for k in ("PATH", "STUB_LOG")}
        os.environ["STUB_LOG"] = self.log
        self.addCleanup(self.restaura)
        self.arquivos = {}

    def restaura(self):
        for k, v in self.salvos.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for k in [k for k in os.environ if k.startswith("STUB_") and k != "STUB_LOG"]:
            os.environ.pop(k)

    def falsos(self):
        os.environ["PATH"] = BIN + os.pathsep + self.salvos["PATH"]

    def env(self, **kw):
        os.environ.update(kw)

    def midia(self, id_, caminho, timeout=None):
        with open(caminho, "wb") as f:
            f.write(self.arquivos[id_])

    def prepara(self, unidades, **cfg):
        return cv.preparar({**CFG, **cfg}, unidades, self.pasta, self.midia)

    def texto(self, conteudo):
        c = os.path.join(self.tmp.name, "texto.txt")
        with open(c, "w") as f:
            f.write(conteudo)
        os.environ["STUB_PDF_TEXTO"] = c


class Imagem(Base):
    def test_imagem_valida_vira_arquivo_com_nome_gerado_e_serve_a_quem_o_plano_disse(self):
        self.arquivos["x1"] = ap.png(40, 30)
        r = self.prepara([unidade(1, para=("m5", "m6"))])
        self.assertEqual([(i["id"], i["para"], os.path.basename(i["caminho"])) for i in r["imagens"]],
                         [("x1", ["m5", "m6"], "anexo-1.png")])
        self.assertEqual(r["omitidos"], [])
        self.assertEqual(oct(os.stat(self.pasta).st_mode & 0o777), "0o700")

    def test_imagem_que_declara_pixels_demais_e_omitida_sem_ser_decodificada(self):
        self.arquivos["x1"] = ap.png_cabecalho(60000, 60000)
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["imagem grande demais"])

    def test_tipo_nao_aceito_pelos_bytes(self):
        self.arquivos["x1"] = b"GIF89a....."
        self.arquivos["x2"] = ap.png(10, 10)
        self.arquivos["x3"] = ap.pdf_com_texto()
        r = self.prepara([unidade(1)], anexos=["imagem"])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["tipo não aceito"])
        self.assertEqual([o["motivo"] for o in self.prepara([unidade(3)], anexos=["imagem"])["omitidos"]],
                         ["tipo não aceito"])
        self.assertEqual([o["motivo"] for o in self.prepara([unidade(2)], anexos=["pdf"])["omitidos"]],
                         ["tipo não aceito"])

    def test_arquivo_acima_do_teto_de_bytes_depois_de_baixado_e_omitido(self):
        self.arquivos["x1"] = ap.png(10, 10)
        r = self.prepara([unidade(1)], anexo_max_bytes=1024)
        self.assertEqual(len(r["imagens"]), 1)  # o png pequeno cabe em 1024 bytes
        self.arquivos["x1"] = ap.png(10, 10) + b"\0" * 2000
        r = self.prepara([unidade(1)], anexo_max_bytes=1024)
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["grande demais"])

    def test_falha_ao_baixar_omite_so_aquele_anexo(self):
        self.arquivos["x2"] = ap.png(10, 10)
        r = self.prepara([unidade(1), unidade(2)])  # x1 não está em self.arquivos: a midia levanta
        self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x1", "não baixou")])
        self.assertEqual([i["id"] for i in r["imagens"]], ["x2"])

    def test_a_cota_de_unidades_e_o_max_anexos(self):
        self.arquivos["x1"] = ap.png(10, 10)
        self.arquivos["x2"] = ap.png(10, 10)
        r = self.prepara([unidade(1), unidade(2)], max_anexos=1)
        self.assertEqual([i["id"] for i in r["imagens"]], ["x1"])
        self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x2", an.MOTIVO_COTA)])

    def test_orcamento_de_tempo_esgotado_omite_o_resto(self):
        self.arquivos["x1"] = ap.png(10, 10)
        self.arquivos["x2"] = ap.png(10, 10)
        agora = [0.0]

        def relogio():
            agora[0] += 20  # cada consulta ao relógio gasta 20 s: o orçamento de 30 s acaba cedo
            return agora[0]
        r = cv.preparar({**CFG, "anexo_orcamento_s": 30}, [unidade(1), unidade(2)], self.pasta, self.midia, relogio)
        self.assertEqual({o["motivo"] for o in r["omitidos"]}, {"tempo esgotado"})


class PdfComOsFalsos(Base):
    def setUp(self):
        super().setUp()
        self.falsos()
        self.arquivos["x1"] = ap.pdf_com_texto()

    def chamadas(self):
        with open(self.log) as f:
            return f.read()

    def test_pdf_com_texto_vira_texto_e_conta_uma_unidade(self):
        self.texto("Passageiro sintetico, voo XX0000 as 10h.")
        self.env(STUB_PDF_PAGINAS="10")
        r = self.prepara([unidade(1)])
        self.assertEqual(r["imagens"], [])
        t = r["textos"][0]
        self.assertEqual((t["id"], t["texto"], t["paginas"], t["cortado"]),
                         ("x1", "Passageiro sintetico, voo XX0000 as 10h.", {"de": 1, "ate": 3, "total": 10}, False))
        self.assertIn("pdftotext -l 3 -layout", self.chamadas())
        self.assertNotIn("pdftoppm", self.chamadas())

    def test_texto_longo_e_cortado_por_anexo_e_no_total_e_perde_os_caracteres_de_controle(self):
        self.texto("a\x07b" * 50000)
        r = self.prepara([unidade(1)], anexo_max_caracteres=300)
        self.assertEqual(len(r["textos"][0]["texto"]), 300)
        self.assertTrue(r["textos"][0]["cortado"])
        self.assertNotIn("\x07", r["textos"][0]["texto"])
        self.arquivos["x2"] = ap.pdf_com_texto()
        r = self.prepara([unidade(1), unidade(2)], anexo_max_caracteres=300, anexo_max_caracteres_total=400)
        self.assertEqual([len(t["texto"]) for t in r["textos"]], [300, 100])

    def test_texto_de_150_mil_caracteres_cabe_no_limite_do_argumento(self):
        self.texto("palavra " * 20000)
        r = self.prepara([unidade(1)])
        self.assertLessEqual(sum(len(t["texto"]) for t in r["textos"]), CFG["anexo_max_caracteres_total"])

    def test_pdf_sem_texto_vira_imagens_ate_max_paginas(self):
        self.env(STUB_PDF_PAGINAS="5")
        r = self.prepara([unidade(1)])
        self.assertEqual(len(r["imagens"]), 3)
        self.assertEqual(r["imagens"][0]["paginas"], {"de": 1, "ate": 3, "total": 5})
        self.assertIn("-scale-to 1500", self.chamadas())

    def test_pdf_escaneado_nao_tira_a_imagem_de_outra_pessoa(self):
        self.env(STUB_PDF_PAGINAS="3")
        self.arquivos["x2"] = ap.png(10, 10)
        r = self.prepara([unidade(1, para=("m5",)), unidade(2, para=("m6",))])
        self.assertEqual([(i["id"], i["para"]) for i in r["imagens"]],
                         [("x1", ["m5"]), ("x1", ["m5"]), ("x2", ["m6"])])  # duas páginas e a imagem do outro

    def test_png_de_um_pixel_com_saida_zero_e_omitido_e_a_saida_parcial_some(self):
        self.env(STUB_PNG_1X1="1", STUB_PDF_PAGINAS="2")
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão falhou"])
        self.assertEqual([f for f in os.listdir(self.pasta) if f.startswith("pagina-")], [])

    def test_so_a_assinatura_png_nao_basta_o_lado_maior_tem_de_ser_o_pedido(self):
        self.env(STUB_PNG_DIM="800x600")
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão falhou"])

    def test_pdftoppm_que_falha_depois_de_gravar_paginas_nao_deixa_nada_no_disco(self):
        self.env(STUB_PDF_PAGINAS="3", STUB_PDFPPM_RC_DEPOIS="134")
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão falhou"])
        self.assertEqual([f for f in os.listdir(self.pasta) if f.startswith("pagina-")], [])

    def test_cada_falha_do_poppler_omite_so_aquele_anexo_e_o_seguinte_segue(self):
        self.arquivos["x2"] = ap.png(10, 10)
        for var, motivo in (("STUB_PDFINFO_RC", "PDF ilegível"), ("STUB_PDFTEXT_RC", "PDF ilegível"),
                            ("STUB_PDFPPM_RC", "conversão falhou")):
            self.env(**{var: "134"})
            r = self.prepara([unidade(1), unidade(2)])
            self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x1", motivo)], var)
            self.assertEqual([i["id"] for i in r["imagens"]], ["x2"], var)
            os.environ.pop(var)

    def test_conversao_que_passa_do_tempo_e_omitida(self):
        self.env(STUB_PDF_DEMORA_S="5")
        r = self.prepara([unidade(1)], anexo_conversao_s=1)
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão estourou o tempo"])

    def test_poppler_ausente_omite_com_motivo(self):
        os.environ["PATH"] = "/nao-existe"
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão indisponível"])

    def test_erro_padrao_do_poppler_com_byte_invalido_nao_derruba_nem_vaza(self):
        self.env(STUB_PDF_ERRO_BYTES="1", STUB_PDF_PAGINAS="2")
        r = self.prepara([unidade(1)])
        self.assertEqual(len(r["imagens"]), 2)
        self.assertNotIn("invalido", repr(r))

    def test_excecao_inesperada_de_um_anexo_e_omissao_com_o_tipo_do_erro_e_sem_a_mensagem(self):
        from unittest import mock
        self.arquivos["x1"] = ap.pdf_com_texto()
        self.arquivos["x2"] = ap.png(10, 10)
        real = an.tipo_pelos_bytes
        chamadas = []

        def tipo(dados):
            chamadas.append(1)
            if len(chamadas) == 1:
                raise RuntimeError("segredo do erro")
            return real(dados)
        with mock.patch.object(an, "tipo_pelos_bytes", tipo):
            r = self.prepara([unidade(1), unidade(2)])
        self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x1", "falha (RuntimeError)")])
        self.assertEqual([i["id"] for i in r["imagens"]], ["x2"])
        self.assertNotIn("segredo", repr(r))


class PastaTempoETexto(Base):
    def setUp(self):
        super().setUp()
        self.falsos()
        self.arquivos["x1"] = ap.pdf_com_texto()

    def test_o_filho_do_poppler_roda_com_core_de_1_byte_memoria_e_arquivo_limitados(self):
        self.prepara([unidade(1)])
        with open(self.log) as f:
            linha = [x for x in f.read().splitlines() if x.startswith("limites")][0]
        self.assertEqual(linha, f"limites core=1 as={cv.LIMITE_MEMORIA} fsize={cv.LIMITE_ARQUIVO}")

    def test_pagina_sobrada_de_um_pdf_anterior_na_mesma_pasta_nao_e_entregue(self):
        os.makedirs(self.pasta)
        for velho in ("pagina-1-01.png", "anexo-1.bin", "anexo-1.pdf", "texto.txt"):
            with open(os.path.join(self.pasta, velho), "wb") as f:
                f.write(ap.png(1500, 100))
        self.env(STUB_PDF_PAGINAS="1")
        r = self.prepara([unidade(1)])
        self.assertEqual([os.path.basename(i["caminho"]) for i in r["imagens"]], ["pagina-1-1.png"])
        self.assertFalse(os.path.exists(os.path.join(self.pasta, "pagina-1-01.png")))

    def test_pasta_que_e_arquivo_ou_atalho_omite_tudo_sem_derrubar_nem_seguir_o_atalho(self):
        with open(self.pasta, "w") as f:
            f.write("sou um arquivo")
        r = self.prepara([unidade(1), unidade(2)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["pasta de anexos indisponível"] * 2)
        os.unlink(self.pasta)
        alvo = os.path.join(self.tmp.name, "alvo")
        os.makedirs(alvo, mode=0o755)
        os.symlink(alvo, self.pasta)
        r = self.prepara([unidade(1)])
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["pasta de anexos inválida"])
        self.assertEqual((oct(os.stat(alvo).st_mode & 0o777), os.listdir(alvo)), ("0o755", []))

    def test_o_orcamento_vale_para_o_preparo_inteiro_cada_processo_leva_so_o_que_resta(self):
        import time
        self.env(STUB_PDF_DEMORA_S="2")  # pdfinfo 2 s; o pdftotext já começa com 1 s de orçamento e estoura
        ini = time.monotonic()
        r = self.prepara([unidade(1)], anexo_orcamento_s=3, anexo_conversao_s=10)
        self.assertLess(time.monotonic() - ini, 4.5)
        self.assertEqual([o["motivo"] for o in r["omitidos"]], ["conversão estourou o tempo"])

    def test_o_download_recebe_so_o_que_resta_do_orcamento(self):
        recebidos = []
        agora = [100.0]

        def relogio():
            return agora[0]

        def midia(id_, caminho, timeout):
            recebidos.append(timeout)
            agora[0] += 40  # o primeiro download gasta quase todo o orçamento
            with open(caminho, "wb") as f:
                f.write(ap.png(10, 10))
        cv.preparar({**CFG, "anexo_orcamento_s": 50}, [unidade(1), unidade(2)], self.pasta, midia, relogio)
        self.assertEqual(recebidos, [25, 10])  # o teto de 25 s do download, depois só os 10 s que restavam

    def test_texto_perde_controle_bidi_largura_zero_e_separadores_de_linha_do_unicode(self):
        self.texto("ESC\x1b[31m C1\x85 bidi\u202e zw\u200b linha\u2028 par\u2029 fim com texto bastante")
        r = self.prepara([unidade(1)])
        t = r["textos"][0]["texto"]
        for ruim in ("\x1b", "\x85", "\u202e", "\u200b", "\u2028", "\u2029"):
            self.assertNotIn(ruim, t)
        self.assertEqual(t.splitlines(), t.split("\n"))
        self.assertIn("fim com texto bastante", t)

    def test_cortado_tambem_quando_so_o_arquivo_de_texto_era_maior_que_o_lido(self):
        self.texto(("a" + "\x07" * 5) * 7000)  # 42.000 bytes; o que se lê (1.204) rende só 200 letras
        r = self.prepara([unidade(1)], anexo_max_caracteres=300)
        t = r["textos"][0]
        self.assertEqual(len(t["texto"]), 201)
        self.assertTrue(t["cortado"])

    def test_titulo_do_pdf_que_imita_a_linha_de_paginas_nao_muda_a_contagem(self):
        os.environ["STUB_PDF_PAGINAS"] = "5"
        os.environ["STUB_PDF_TITULO"] = "x\nPages: 1"
        r = self.prepara([unidade(1)])
        self.assertEqual(r["imagens"][0]["paginas"]["total"], 5)

    def test_pdf_cifrado_omite_so_aquele_anexo(self):
        self.arquivos["x2"] = ap.png(10, 10)
        self.env(STUB_PDFINFO_RC="1")  # pdfinfo: "Command Line Error: Incorrect password"
        r = self.prepara([unidade(1), unidade(2)])
        self.assertEqual([(o["id"], o["motivo"]) for o in r["omitidos"]], [("x1", "PDF ilegível")])
        self.assertEqual([i["id"] for i in r["imagens"]], ["x2"])

    def test_o_erro_do_poppler_vai_para_o_descarte_e_nunca_para_o_erro_padrao_do_atento(self):
        import subprocess
        from unittest import mock
        visto = []
        real = subprocess.run

        def espia(*a, **k):
            visto.append(k.get("stderr"))
            return real(*a, **k)
        with mock.patch("subprocess.run", espia):
            self.prepara([unidade(1)])
        self.assertTrue(visto)
        self.assertEqual(set(visto), {subprocess.DEVNULL})


class Esvaziar(Base):
    def test_apaga_so_os_nomes_que_o_atento_gera_e_nao_segue_atalho_nem_entra_em_subpasta(self):
        os.makedirs(self.pasta)
        gerados = ("anexo-1.png", "anexo-2.bin", "anexo-3.pdf", "pagina-1-01.png", "pagina-12-3.png", "info.txt", "texto.txt")
        alheios = ("importante.txt", "anexo-x.png", "foto.png", ".atento-anexos-em-consulta", "notas.pdf")
        for nome in (*gerados, *alheios):
            with open(os.path.join(self.pasta, nome), "w") as f:
                f.write("x")
        os.makedirs(os.path.join(self.pasta, "anexo-9.png"))  # pasta com nome de gerado: não se apaga
        self.assertEqual(cv.esvaziar(self.pasta), [])
        self.assertEqual(sorted(os.listdir(self.pasta)), sorted([*alheios, "anexo-9.png"]))

    def test_pasta_que_e_atalho_nao_e_seguida_e_atalho_dentro_dela_nao_leva_o_alvo(self):
        alvo = os.path.join(self.tmp.name, "alvo")
        os.makedirs(alvo)
        with open(os.path.join(alvo, "anexo-1.png"), "w") as f:
            f.write("de outro")
        os.symlink(alvo, self.pasta)
        self.assertEqual(cv.esvaziar(self.pasta), [])
        self.assertEqual(os.listdir(alvo), ["anexo-1.png"])
        os.unlink(self.pasta)
        os.makedirs(self.pasta)
        os.symlink(os.path.join(alvo, "anexo-1.png"), os.path.join(self.pasta, "anexo-1.png"))
        cv.esvaziar(self.pasta)
        self.assertEqual(os.listdir(alvo), ["anexo-1.png"])  # apagou o atalho, não o arquivo para onde ele aponta

    def test_pasta_sem_permissao_nao_levanta_e_diz_o_que_nao_apagou(self):
        os.makedirs(self.pasta)
        with open(os.path.join(self.pasta, "anexo-1.png"), "w") as f:
            f.write("x")
        os.chmod(self.pasta, 0o500)
        self.addCleanup(os.chmod, self.pasta, 0o700)
        self.assertEqual(cv.esvaziar(self.pasta), ["anexo-1.png"])
        self.assertEqual(cv.esvaziar(os.path.join(self.tmp.name, "nao-existe")), [])


class ComOPopplerDeVerdade(Base):
    """Os limites só se provam com o poppler real: o CI instala o pacote, e sem ele estes testes FALHAM."""

    def setUp(self):
        super().setUp()
        for binario in cv_binarios():
            self.assertIsNotNone(shutil.which(binario), f"{binario} não está instalado (poppler-utils)")

    def test_pagina_gigante_termina_depressa_e_dentro_do_limite_de_memoria(self):
        import time
        self.arquivos["x1"] = ap.pdf_de_pagina_gigante()
        ini = time.monotonic()
        r = self.prepara([unidade(1)])
        self.assertLess(time.monotonic() - ini, 10)
        self.assertEqual(len(r["imagens"]), 1, r["omitidos"])
        with open(r["imagens"][0]["caminho"], "rb") as f:
            self.assertEqual(max(an.dimensoes(f.read(65536))), cv.LADO_DA_PAGINA)

    def test_pdf_pequeno_que_se_expande_nao_passa_do_tempo_nem_deixa_core(self):
        """Quanto o `pdftotext` gasta com este PDF depende da versão do poppler (o do CI lê sem estourar os 512 MB):
        o que vale é terminar dentro do tempo, sem core, e entregar ou omitir, nunca derrubar."""
        import time
        self.arquivos["x1"] = ap.pdf_que_se_expande()
        ini = time.monotonic()
        r = self.prepara([unidade(1)])
        self.assertLess(time.monotonic() - ini, 15)
        self.assertEqual(len(r["textos"]) + len(r["imagens"]) + len(r["omitidos"]) > 0, True)
        for o in r["omitidos"]:
            self.assertIn(o["motivo"], ("PDF ilegível", "conversão estourou o tempo", "conversão falhou"))
        self.assertFalse([f for f in os.listdir(self.tmp.name) + os.listdir(self.pasta) if f.startswith("core")])

    def test_o_limite_de_memoria_do_filho_vale(self):
        """Determinístico, sem depender do poppler: um filho que pede mais que o limite morre ao alocar."""
        import subprocess
        import sys
        r = subprocess.run([sys.executable, "-c", f"x = bytearray({cv.LIMITE_MEMORIA + 200 * 1024 * 1024})"],
                           preexec_fn=cv._limites, capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run([sys.executable, "-c", "x = bytearray(50 * 1024 * 1024)"], preexec_fn=cv._limites,
                           capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_pagina_de_pdf_anterior_na_mesma_pasta_nunca_vira_a_do_pdf_novo(self):
        import hashlib
        self.arquivos["x1"] = ap.pdf_sem_texto(12)
        primeiro = self.prepara([unidade(1)], max_paginas=5, max_anexos=5)
        hashes = {hashlib.sha256(open(i["caminho"], "rb").read()).hexdigest() for i in primeiro["imagens"]}
        self.assertEqual(len(primeiro["imagens"]), 5)
        self.arquivos["x1"] = ap.pdf_paginas(1, lambda i: b"0 0 m 100 500 l S 50 w", largura=300, altura=900)
        segundo = self.prepara([unidade(1)], max_paginas=5, max_anexos=5)
        self.assertEqual(len(segundo["imagens"]), 1)
        self.assertEqual([os.path.basename(i["caminho"]) for i in segundo["imagens"]], ["pagina-1-1.png"])
        self.assertNotIn(hashlib.sha256(open(segundo["imagens"][0]["caminho"], "rb").read()).hexdigest(), hashes)

    def test_pdf_com_texto_e_pdf_sem_texto_de_verdade(self):
        self.arquivos["x1"] = ap.pdf_com_texto(2)
        self.arquivos["x2"] = ap.pdf_sem_texto(3)
        r = self.prepara([unidade(1), unidade(2)])
        self.assertIn("texto sintetico de teste", r["textos"][0]["texto"])
        self.assertEqual(r["textos"][0]["paginas"], {"de": 1, "ate": 2, "total": 2})
        self.assertEqual(len(r["imagens"]), 2)  # sobram 2 unidades na cota de 3


def cv_binarios():
    return ("pdfinfo", "pdftotext", "pdftoppm")


class BaixarPelaBorda(Base):
    """`Reais.midia` com o `malote` falso: o código de saída do malote vira ErroAtento."""

    def reais(self):
        from atento import bordas
        return bordas.Reais({**cf.PADROES, "nome": "g", "conversa_id": "c1"}, {}, bordas.Prazo(30), 0)

    def test_baixa_para_o_caminho_pedido_e_falha_com_o_codigo_do_malote(self):
        from atento.erros import ErroAtento
        self.falsos()
        origem = os.path.join(self.tmp.name, "origem.png")
        with open(origem, "wb") as f:
            f.write(ap.png(10, 10))
        self.env(STUB_MIDIA_ARQUIVO=origem)
        destino = os.path.join(self.tmp.name, "saida.bin")
        self.reais().midia("x1", destino, 5)
        with open(destino, "rb") as a, open(origem, "rb") as b:
            self.assertEqual(a.read(), b.read())
        with open(self.log) as f:
            self.assertIn("malote midia x1 --saida " + destino, f.read())
        for rc in ("1", "6"):
            self.env(STUB_MIDIA_RC=rc)
            with self.assertRaises(ErroAtento) as e:
                self.reais().midia("x1", destino, 5)
            self.assertIn(f"saiu {rc}", str(e.exception))


if __name__ == "__main__":
    unittest.main()
