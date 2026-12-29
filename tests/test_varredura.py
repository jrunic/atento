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


class VarreduraDeBinario(unittest.TestCase):
    """Arquivo que não é texto não passa pela varredura de termos: o repo público não versiona binário."""

    SCRIPT = os.path.abspath(caminho)
    PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(32))

    def repo(self, arquivos):
        import subprocess
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@g.us", *a], cwd=d,
                                        capture_output=True, text=True, check=True)
        git("init", "-q")
        for nome, dados in arquivos.items():
            with open(os.path.join(d, nome), "wb") as f:
                f.write(dados)
        git("add", "--", *arquivos)
        git("commit", "-q", "-m", "x")
        with open(os.path.join(d, "termos.txt"), "w") as f:
            f.write("# vazia\n")
        return d, git

    def varrer(self, d, *extra):
        import subprocess
        import sys
        return subprocess.run([sys.executable, self.SCRIPT, os.path.join(d, "termos.txt"), *extra], cwd=d,
                              capture_output=True, text=True)

    def test_png_pdf_jpeg_gif_webp_e_nao_utf8_na_arvore_sao_achados(self):
        casos = {"a.png": self.PNG, "b.pdf": b"%PDF-1.4\n%x\n", "c.jpg": b"\xff\xd8\xff\xe0" + b"x" * 8,
                 "d.gif": b"GIF89a" + b"x" * 8, "e.webp": b"RIFFabcdWEBPVP8 ",
                 "f.bin": b"\xff\xfetexto sem byte nulo", "g.dat": b"texto valido\x00com nulo"}
        for nome, dados in casos.items():
            d, _ = self.repo({nome: dados})
            r = self.varrer(d)
            self.assertEqual(r.returncode, 1, nome)
            self.assertIn(f"{nome}: binário versionado", r.stdout)

    def test_so_texto_passa(self):
        d, _ = self.repo({"a.md": "texto com acentuação, é ã\n".encode(), "b.py": b"print(1)\n"})
        self.assertEqual(self.varrer(d, "--historico").returncode, 0)

    def test_binario_que_ja_saiu_da_arvore_ainda_e_achado_no_historico_e_so_nele(self):
        d, git = self.repo({"a.png": self.PNG, "b.md": b"oi\n"})
        git("rm", "-q", "--", "a.png")
        git("commit", "-q", "-m", "tira")
        self.assertEqual(self.varrer(d).returncode, 0)
        r = self.varrer(d, "--historico")
        self.assertEqual(r.returncode, 1)
        self.assertIn("histórico: a.png: binário versionado", r.stdout)

    def test_a_assinatura_no_meio_do_arquivo_de_texto_nao_conta(self):
        d, _ = self.repo({"a.md": b"o texto cita %PDF- e PNG no meio\n"})
        self.assertEqual(self.varrer(d).returncode, 0)

    def test_binario_que_so_entrou_no_commit_de_merge_e_achado_no_historico(self):
        d, git = self.repo({"a.md": b"base\n"})
        git("checkout", "-q", "-b", "lado")
        with open(os.path.join(d, "lado.md"), "wb") as f:
            f.write(b"lado\n")
        git("add", "--", "lado.md")
        git("commit", "-q", "-m", "lado")
        git("checkout", "-q", "-")
        with open(os.path.join(d, "principal.md"), "wb") as f:
            f.write(b"principal\n")
        git("add", "--", "principal.md")
        git("commit", "-q", "-m", "principal")
        git("merge", "-q", "--no-commit", "--no-ff", "lado")
        with open(os.path.join(d, "so-no-merge.png"), "wb") as f:
            f.write(self.PNG)
        git("add", "--", "so-no-merge.png")
        git("commit", "-q", "-m", "merge")
        git("rm", "-q", "--", "so-no-merge.png")
        git("commit", "-q", "-m", "tira")
        r = self.varrer(d, "--historico")
        self.assertEqual(r.returncode, 1)
        self.assertIn("so-no-merge.png: binário versionado", r.stdout)

    def test_atalho_trocado_por_binario_e_achado(self):
        d, git = self.repo({"alvo.md": b"texto\n"})
        os.symlink("alvo.md", os.path.join(d, "ligacao"))
        git("add", "--", "ligacao")
        git("commit", "-q", "-m", "atalho")
        os.unlink(os.path.join(d, "ligacao"))
        with open(os.path.join(d, "ligacao"), "wb") as f:
            f.write(self.PNG)
        git("add", "--", "ligacao")
        git("commit", "-q", "-m", "binario no lugar do atalho")
        git("rm", "-q", "--", "ligacao")
        git("commit", "-q", "-m", "tira")
        r = self.varrer(d, "--historico")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ligacao: binário versionado", r.stdout)

    def test_texto_que_nao_e_utf8_no_historico_e_achado_sem_traceback(self):
        d, git = self.repo({"a.txt": "café\n".encode("latin-1")})
        git("rm", "-q", "--", "a.txt")
        git("commit", "-q", "-m", "tira")
        r = self.varrer(d, "--historico")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("a.txt: binário versionado", r.stdout)

    def test_binario_so_de_outro_branch_nao_mesclado_e_achado(self):
        d, git = self.repo({"a.md": b"base\n"})
        git("checkout", "-q", "-b", "outro")
        with open(os.path.join(d, "x.png"), "wb") as f:
            f.write(self.PNG)
        git("add", "--", "x.png")
        git("commit", "-q", "-m", "png no outro branch")
        git("checkout", "-q", "-")
        r = self.varrer(d, "--historico")
        self.assertEqual(r.returncode, 1)
        self.assertIn("x.png: binário versionado", r.stdout)

