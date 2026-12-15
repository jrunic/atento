import importlib.util
import os
import unittest

caminho = os.path.join(os.path.dirname(__file__), "..", "scripts", "varredura.py")
spec = importlib.util.spec_from_file_location("varredura", caminho)
varredura = importlib.util.module_from_spec(spec)
spec.loader.exec_module(varredura)


class Varredura(unittest.TestCase):
    def test_acha_termo_da_lista_sem_diferenciar_caixa(self):
        achados = varredura.varrer_texto("fala com o Fulano Sintético hoje", ["fulano sintético"], "a.md")
        self.assertEqual(achados, [("a.md", 1, "fulano sintético")])

    def test_acha_caminho_absoluto_e_email_mesmo_sem_lista(self):
        texto = "veja " + "/ho" + "me/alguem/x e escreva para alguem" + "@exemplo" + ".com"
        nomes = sorted(o for _, _, o in varredura.varrer_texto(texto, []))
        self.assertEqual(nomes, ["caminho absoluto de usuário", "e-mail"])

    def test_termo_casa_como_palavra_inteira(self):
        self.assertEqual(varredura.varrer_texto("o fulanado e a lista", ["fulano"]), [])
        self.assertEqual(len(varredura.varrer_texto("fala com o Fulano.", ["fulano"])), 1)
        self.assertEqual(len(varredura.varrer_texto("o provider prefixo-xyz", ["prefixo-"])), 1)

    def test_endereco_de_grupo_nao_e_email(self):
        self.assertEqual(varredura.varrer_texto("grupo 120000000000000001@g.us", []), [])

    def test_historico_ignora_a_linha_de_coautoria_e_so_ela(self):
        saida = "feat: x\n\nCo-Authored-By: Alguem <alguem" + "@exemplo" + ".com>\n+linha do diff"
        texto = varredura.texto_do_historico(saida)
        self.assertNotIn("Co-Authored-By", texto)
        self.assertIn("+linha do diff", texto)

    def test_acha_telefone_e_endereco_numerico_reais_mas_nao_os_sinteticos(self):
        real = "\n".join(["fone 55" + "65999998888", "grupo 120363" + "123456789012" + "@g.us",
                          "conta 9876543210123" + "@lid"])
        nomes = sorted(o for _, _, o in varredura.varrer_texto(real, []))
        self.assertEqual(nomes.count("telefone"), 1)
        self.assertEqual(nomes.count("endereço numérico de grupo ou conta"), 2)
        sintetico = "fone 5500000000000 e 120000000000000001@g.us e grupo@g.us"
        self.assertEqual(varredura.varrer_texto(sintetico, []), [])

    def test_texto_limpo_nao_acha_nada(self):
        self.assertEqual(varredura.varrer_texto("Persona responde no Grupo.", ["fulano"]), [])

    def test_comentario_e_linha_vazia_da_lista_sao_ignorados(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# comentário\n\nfulano\n")
        try:
            self.assertEqual(varredura.ler_termos(f.name), ["fulano"])
        finally:
            os.remove(f.name)
