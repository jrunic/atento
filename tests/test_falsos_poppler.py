"""Os falsos de `pdfinfo`, `pdftotext` e `pdftoppm`: o contrato que os testes de conversão assumem."""
import os
import struct
import subprocess
import tempfile
import unittest

BIN = os.path.join(os.path.dirname(__file__), "fixtures", "bin")


def dimensao(caminho):
    with open(caminho, "rb") as f:
        dados = f.read(32)
    assert dados[:8] == b"\x89PNG\r\n\x1a\n", "não é PNG"
    return struct.unpack(">II", dados[16:24])


class FalsosDoPoppler(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = os.path.join(self.tmp.name, "chamadas.log")
        self.env = {**os.environ, "PATH": BIN + os.pathsep + os.environ["PATH"], "STUB_LOG": self.log}

    def roda(self, *args, **env):
        return subprocess.run(list(args), capture_output=True, env={**self.env, **env}, cwd=self.tmp.name)

    def test_pdfinfo_devolve_as_paginas_do_cenario_e_falha_a_pedido(self):
        self.assertIn(b"Pages:          1", self.roda("pdfinfo", "a.pdf").stdout)
        self.assertIn(b"Pages:          7", self.roda("pdfinfo", "a.pdf", STUB_PDF_PAGINAS="7").stdout)
        self.assertEqual(self.roda("pdfinfo", "a.pdf", STUB_PDFINFO_RC="1").returncode, 1)

    def test_pdftotext_escreve_o_texto_do_cenario_na_saida_ou_no_arquivo(self):
        texto = os.path.join(self.tmp.name, "texto.txt")
        with open(texto, "w") as f:
            f.write("conteudo sintetico")
        self.assertEqual(self.roda("pdftotext", "-l", "3", "a.pdf", "-", STUB_PDF_TEXTO=texto).stdout,
                         b"conteudo sintetico")
        self.roda("pdftotext", "a.pdf", "saida.txt", STUB_PDF_TEXTO=texto)
        self.assertEqual(open(os.path.join(self.tmp.name, "saida.txt")).read(), "conteudo sintetico")
        self.assertEqual(self.roda("pdftotext", "a.pdf", "-").stdout, b"")  # sem cenário, PDF sem texto

    def test_pdftotext_falha_e_manda_bytes_invalidos_ao_erro_padrao_a_pedido(self):
        self.assertEqual(self.roda("pdftotext", "a.pdf", "-", STUB_PDFTEXT_RC="134").returncode, 134)
        r = self.roda("pdftotext", "a.pdf", "-", STUB_PDF_ERRO_BYTES="1")
        with self.assertRaises(UnicodeDecodeError):
            r.stderr.decode("utf-8")

    def test_pdftoppm_grava_uma_pagina_por_l_com_a_dimensao_do_cenario(self):
        r = self.roda("pdftoppm", "-scale-to", "1500", "-l", "3", "-png", "a.pdf", "pg")
        self.assertEqual(r.returncode, 0)
        for p in (1, 2, 3):
            self.assertEqual(dimensao(os.path.join(self.tmp.name, f"pg-{p}.png")), (1060, 1500))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "pg-4.png")))
        self.roda("pdftoppm", "-png", "a.pdf", "um", STUB_PNG_DIM="40x30")
        self.assertEqual(dimensao(os.path.join(self.tmp.name, "um-1.png")), (40, 30))

    def test_pdftoppm_sem_memoria_sai_0_com_png_de_um_pixel(self):
        r = self.roda("pdftoppm", "-png", "a.pdf", "x", STUB_PNG_1X1="1")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(dimensao(os.path.join(self.tmp.name, "x-1.png")), (1, 1))
        self.assertEqual(self.roda("pdftoppm", "-png", "a.pdf", "y", STUB_PDFPPM_RC="2").returncode, 2)

    def test_toda_chamada_fica_registrada(self):
        self.roda("pdfinfo", "a.pdf")
        self.roda("pdftoppm", "-png", "a.pdf", "z")
        log = open(self.log).read()
        self.assertIn("pdfinfo a.pdf", log)
        self.assertIn("pdftoppm -png a.pdf z", log)


if __name__ == "__main__":
    unittest.main()
