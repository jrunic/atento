"""As chaves de anexo: padrão, tipo, faixa, relação entre elas e a dependência do poppler."""
import os
import tempfile
import unittest
from unittest import mock

from atento import configuracao as cf
from atento.erros import ErroAtento

EXEMPLO = os.path.join(os.path.dirname(__file__), "..", "exemplos", "grupo.toml")

PADROES_ESPERADOS = {
    "anexos": [], "max_anexos": 3, "anexo_max_bytes": 5 * 1024 * 1024, "anexo_max_pixels": 25_000_000,
    "max_paginas": 3, "anexo_max_caracteres": 8000, "anexo_max_caracteres_total": 20000, "anexo_conversao_s": 10,
    "anexo_orcamento_s": 30, "anexo_espera_s": 90, "anexos_janela_s": 300,
}


def carregar(extra="", com_poppler=True):
    with open(EXEMPLO) as g:
        texto = g.read()
    with tempfile.TemporaryDirectory() as d:
        c = os.path.join(d, "g.toml")
        with open(c, "w") as f:
            f.write(extra + "\n" + texto)
        with mock.patch("shutil.which", lambda nome: "/usr/bin/" + nome if com_poppler else None):
            return cf.carregar_configuracao(c)


class PadroesEFaixas(unittest.TestCase):
    def test_padroes(self):
        cfg = carregar()
        for chave, valor in PADROES_ESPERADOS.items():
            self.assertEqual(cfg[chave], valor, chave)

    def test_valores_validos_nas_pontas_sao_aceitos(self):
        for linha in ('anexos = ["imagem"]', 'anexos = ["pdf", "imagem"]', "max_anexos = 1", "max_anexos = 5",
                      "max_paginas = 1", "max_paginas = 5", "anexo_max_bytes = 1024",
                      "anexo_max_bytes = 52428800", "anexo_max_pixels = 1000000", "anexo_max_pixels = 50000000",
                      "anexo_conversao_s = 1", "anexo_conversao_s = 60", "anexo_espera_s = 0", "anexo_espera_s = 120",
                      "anexo_max_caracteres = 100", "anexo_max_caracteres_total = 100", "anexos_janela_s = 30"):
            carregar(linha)

    def test_tipo_ou_faixa_errados_abortam_o_grupo(self):
        ruins = ['anexos = true', 'anexos = "imagem"', 'anexos = ["word"]', 'anexos = ["pdf", "pdf"]',
                 'anexos = [1]', 'max_anexos = 0', 'max_anexos = 6', 'max_anexos = "3"', "max_anexos = true",
                 "max_paginas = 0", "max_paginas = 6", "anexo_max_bytes = 1023", "anexo_max_bytes = 52428801",
                 "anexo_max_pixels = 999999", "anexo_max_pixels = 50000001", "anexo_conversao_s = 0",
                 "anexo_conversao_s = 61", "anexo_espera_s = -1", "anexo_espera_s = 121", "anexo_max_caracteres = 99",
                 "anexo_max_caracteres_total = 99", "anexos_janela_s = 29", "anexos_janela_s = 2.5"]
        for linha in ruins:
            with self.assertRaises(ErroAtento, msg=linha):
                carregar(linha)

    def test_a_mensagem_diz_qual_chave(self):
        with self.assertRaises(ErroAtento) as c:
            carregar("max_paginas = 9")
        self.assertIn("max_paginas", str(c.exception))


class RelacoesComAsOutrasChaves(unittest.TestCase):
    def test_a_janela_dos_anexos_cabe_na_janela_do_grupo_em_unidades_certas(self):
        carregar('anexos = ["imagem"]\njanela_min = 5\nanexos_janela_s = 300')   # 300 s = 5 min: no limite
        with self.assertRaises(ErroAtento):
            carregar('anexos = ["imagem"]\njanela_min = 5\nanexos_janela_s = 301')
        carregar('anexos = ["imagem"]')                                          # o padrão cabe no padrão

    def test_sem_anexos_a_relacao_nao_e_validada_e_o_grupo_antigo_continua_rodando(self):
        carregar("janela_min = 2")                                               # 300 s > 120 s: ignorado com anexos = []

    def test_com_anexos_o_orcamento_cabe_no_prazo_do_tick_e_a_espera_na_idade_maxima(self):
        with self.assertRaises(ErroAtento):
            carregar('anexos = ["imagem"]\nprazo_total_s = 30\nanexo_orcamento_s = 30')
        carregar('anexos = ["imagem"]\nprazo_total_s = 100\nanexo_orcamento_s = 30')
        with self.assertRaises(ErroAtento):
            carregar('anexos = ["imagem"]\nmax_idade_min = 1\nanexo_espera_s = 60')
        with self.assertRaises(ErroAtento):
            carregar('anexos = ["imagem"]\nanexo_orcamento_s = 5\nanexo_conversao_s = 10')

    def test_o_prazo_tem_de_deixar_sobrar_tempo_para_os_anexos_depois_de_reservar_o_modelo(self):
        # espera do modelo 75 s e prazo de 105 s (o teste da Íris): sobram 105 - (75 + 15 + 15) = 0 s: nenhum arquivo entraria
        with self.assertRaises(ErroAtento) as e:
            carregar('anexos = ["imagem"]\nespera_do_modelo_s = 75\nprazo_total_s = 105')
        self.assertIn("sobram 0 s", str(e.exception))
        carregar('anexos = ["imagem"]\nespera_do_modelo_s = 75\nprazo_total_s = 120')       # sobram 15 s >= 10 s de conversão
        with self.assertRaises(ErroAtento):
            carregar('anexos = ["imagem"]\nespera_do_modelo_s = 75\nprazo_total_s = 114')    # sobram 9 s < 10 s
        carregar('anexos = ["imagem"]\nespera_do_modelo_s = 75\nprazo_total_s = 115')       # sobram 10 s: no limite
        carregar("espera_do_modelo_s = 75\nprazo_total_s = 105")                             # sem anexos nada disso vale

    def test_sem_anexos_essas_relacoes_tambem_nao_valem(self):
        carregar("prazo_total_s = 30\nanexo_orcamento_s = 30\nmax_idade_min = 1\nanexo_espera_s = 60")


class DependenciaDoPoppler(unittest.TestCase):
    def test_pdf_sem_o_binario_recusa_o_grupo_dizendo_qual_falta(self):
        for faltando in ("pdfinfo", "pdftotext", "pdftoppm"):
            with mock.patch("shutil.which", lambda nome, f=faltando: None if nome == f else "/usr/bin/" + nome):
                with tempfile.TemporaryDirectory() as d, open(EXEMPLO) as g:
                    c = os.path.join(d, "g.toml")
                    with open(c, "w") as f:
                        f.write('anexos = ["pdf"]\n' + g.read())
                    with self.assertRaises(ErroAtento) as e:
                        cf.carregar_configuracao(c)
                    self.assertIn(faltando, str(e.exception))

    def test_so_imagem_nao_precisa_do_poppler(self):
        carregar('anexos = ["imagem"]', com_poppler=False)

    def test_sem_anexos_nao_olha_o_poppler(self):
        carregar("", com_poppler=False)


if __name__ == "__main__":
    unittest.main()
