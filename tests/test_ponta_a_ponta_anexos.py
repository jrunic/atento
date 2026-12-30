"""O comando `tick` inteiro com `anexos` ligado: malote, paseo e poppler falsos; o que chega ao modelo e o que sobra no disco."""
import os
import subprocess
import sys
import unittest

import arquivos_de_prova as ap
from test_ponta_a_ponta import AGORA, AGORA_MS, Base, RAIZ, mensagem

ANEXO = {"id": "x1", "tipo": "image", "presenca": "presente", "tamanho": 200, "nomeOriginal": None, "caminho": None}


class Anexos(Base, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.escreve_config('anexos = ["imagem", "pdf"]\n')
        self.png = os.path.join(self.tmp.name, "origem.png")
        with open(self.png, "wb") as f:
            f.write(ap.png(40, 30))
        self.env["STUB_MIDIA_ARQUIVO"] = self.png
        foto = mensagem(0, "", 3, anexos=[ANEXO])
        self.escreve(self.mensagens, {"mensagens": [foto, mensagem(1, "@111 o que é isso?", 2)]})
        self.escreve(self.decisao, {"respostas": [{"ref": 2, "texto": "é uma foto", "base": "conversa", "motivo": "x"}],
                                    "silencio": []})
        self.anexos_dir = os.path.join(self.home, "estado", "teste", "anexos")
        self.marca = os.path.join(self.pasta, ".atento-anexos-em-consulta")

    def runs(self):
        """Cada `paseo run` com o pedido inteiro: o log do falso grava o pedido em várias linhas."""
        blocos = []
        for linha in self.chamadas().splitlines():
            if linha.startswith(("paseo ", "malote ", "pdfinfo ", "pdftotext ", "pdftoppm ", "limites ")):
                blocos.append(linha)
            elif blocos:
                blocos[-1] += "\n" + linha
        return [b for b in blocos if b.startswith("paseo run")]

    def test_a_imagem_vai_ao_modelo_com_o_rotulo_e_nada_sobra_no_disco(self):
        gancho = os.path.join(self.tmp.name, "gancho.sh")
        with open(gancho, "w") as f:  # roda dentro do `paseo run`: o que existe enquanto o modelo trabalha
            f.write(f'ls -A "{self.pasta}" "{self.anexos_dir}" >> "{self.log}.durante"\n')
        r = self.tick(STUB_GANCHO_RUN=gancho)
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.runs()
        self.assertEqual(len(run), 1)
        self.assertIn(f"--image {self.anexos_dir}/anexo-1.png", run[0])
        self.assertIn("imagem 1: enviada em [1]; vale para [2]", run[0])
        self.assertIn("malote midia x1 --saida " + os.path.join(self.anexos_dir, "anexo-1.bin"), self.chamadas())
        with open(self.log + ".durante") as f:
            durante = f.read()
        self.assertIn(".atento-anexos-em-consulta", durante)  # a marca existe enquanto a consulta leva arquivo
        self.assertIn("anexo-1.png", durante)
        self.assertEqual(os.listdir(self.anexos_dir), [])
        self.assertFalse(os.path.exists(self.marca))

    def test_sem_anexos_ligado_nao_baixa_nada_e_nao_manda_imagem(self):
        self.escreve_config("")
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("malote midia", self.chamadas())
        self.assertNotIn("--image", self.chamadas())
        self.assertFalse(os.path.exists(self.anexos_dir))

    def test_falha_ao_baixar_nao_derruba_o_tick_e_o_pedido_diz_que_nao_chegou(self):
        r = self.tick(STUB_MIDIA_RC="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.runs()
        self.assertEqual(len(run), 1)
        self.assertNotIn("--image", run[0])
        self.assertIn("não baixou", run[0])
        self.assertFalse(os.path.exists(self.marca))

    def test_consulta_que_o_paseo_recusa_com_imagem_e_repetida_sem_arquivos(self):
        r = self.tick(STUB_PASEO_RC_COM_IMAGEM="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.runs()
        self.assertEqual(len(run), 2)
        self.assertIn("--image", run[0])
        self.assertNotIn("--image", run[1])
        self.assertIn("não puderam ser entregues agora", run[1])
        self.assertEqual(os.listdir(self.anexos_dir), [])
        self.assertFalse(os.path.exists(self.marca))

    def test_pdf_com_texto_chega_como_texto_com_delimitador_e_o_trecho_nao_fica_no_estado_nem_na_trilha(self):
        pdf = os.path.join(self.tmp.name, "doc.pdf")
        with open(pdf, "wb") as f:
            f.write(ap.pdf_com_texto())
        texto = os.path.join(self.tmp.name, "texto.txt")
        with open(texto, "w") as f:
            f.write("TRECHO-SECRETO-DO-PDF numero 12345\nsegunda linha do documento")
        self.env.update(STUB_MIDIA_ARQUIVO=pdf, STUB_PDF_TEXTO=texto, STUB_PDF_PAGINAS="4")
        self.escreve(self.mensagens, {"mensagens": [mensagem(0, "", 3, anexos=[{**ANEXO, "tipo": "document"}]),
                                                    mensagem(1, "@111 resume isso", 2)]})
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.runs()[0]
        self.assertIn("TRECHO-SECRETO-DO-PDF", run)
        self.assertIn("(páginas 1 a 3 de 4)", run)
        self.assertNotIn("--image", run)
        for caminho in (self.estado, self.trilha):
            with open(caminho) as f:
                self.assertNotIn("TRECHO-SECRETO", f.read())
        self.assertNotIn("TRECHO-SECRETO", r.stdout + r.stderr)
        self.assertEqual(os.listdir(self.anexos_dir), [])

    def test_o_inicio_do_comando_varre_a_pasta_de_anexos_mesmo_com_parada_e_grupo_invalido(self):
        os.makedirs(self.anexos_dir)
        for nome in ("anexo-1.png", "anexo-2.pdf", "pagina-1-01.png"):
            with open(os.path.join(self.anexos_dir, nome), "wb") as f:
                f.write(b"resto de um Tick morto")
        outro = os.path.join(self.home, "estado", "morto", "anexos")
        os.makedirs(outro)
        with open(os.path.join(outro, "anexo-1.png"), "wb") as f:
            f.write(b"x")
        self.escreve_config('anexos = ["imagem"]\nchave_que_nao_existe = 1\n')  # o Grupo virou inválido
        with open(os.path.join(self.home, "estado", "PARAR"), "w"):
            pass
        r = self.tick()
        self.assertEqual(os.listdir(self.anexos_dir), [])
        self.assertEqual(os.listdir(outro), [])
        self.assertNotIn("paseo run", self.chamadas())
        self.assertNotIn("Traceback", r.stderr)

    def test_a_marca_que_um_tick_morto_deixou_sai_no_inicio_do_tick_do_grupo(self):
        self.escreve_config('anexos = ["imagem"]\n')
        with open(self.marca, "w"):
            pass
        self.escreve(self.chegadas, {"chegadas": [], "proximo": "m1", "ultima": True})
        self.com_cursor_recente()
        self.tick()
        self.assertFalse(os.path.exists(self.marca))


    def test_duas_pessoas_duas_imagens_cada_rotulo_aponta_para_o_arquivo_certo(self):
        copias = os.path.join(self.tmp.name, "copias")
        os.makedirs(copias)
        a, b = os.path.join(self.tmp.name, "a.png"), os.path.join(self.tmp.name, "b.png")
        with open(a, "wb") as f:
            f.write(ap.png(40, 30))
        with open(b, "wb") as f:
            f.write(ap.png(50, 20))
        self.env.update(STUB_MIDIA_ARQUIVO_XA=a, STUB_MIDIA_ARQUIVO_XB=b, STUB_COPIA_IMAGENS=copias)
        outra = {**ANEXO, "id": "xb"}
        self.escreve(self.mensagens, {"mensagens": [
            mensagem(0, "", 5, anexos=[{**ANEXO, "id": "xa"}]),
            {**mensagem(1, "", 4, anexos=[outra]), "autorId": "a2"},
            mensagem(2, "persona, e esta?", 3),
            {**mensagem(3, "persona, e a minha?", 2), "autorId": "a2"}]})
        self.escreve(self.chegadas, {"chegadas": [{"tipo": "mensagem", "mensagemId": "m2"},
                                                  {"tipo": "mensagem", "mensagemId": "m3"}], "proximo": "m3", "ultima": True})
        self.escreve(self.decisao, {"respostas": [], "silencio": []})
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.runs()[0]
        # a Candidata mais nova (m3, a2) vem primeiro: imagem 1 é a de a2 (b.png), enviada em [2] e válida para [4]
        self.assertIn("imagem 1: enviada em [2]; vale para [4]", run)
        self.assertIn("imagem 2: enviada em [1]; vale para [3]", run)
        with open(os.path.join(copias, "imagem-1.png"), "rb") as f1, open(b, "rb") as fb:
            self.assertEqual(f1.read(), fb.read())
        with open(os.path.join(copias, "imagem-2.png"), "rb") as f2, open(a, "rb") as fa:
            self.assertEqual(f2.read(), fa.read())

    def test_com_pdf_so_de_texto_a_marca_existe_durante_a_consulta_e_a_frase_tira_a_abertura_de_pagina(self):
        self.escreve_config('anexos = ["pdf"]\npesquisa_web = true\n')
        pdf = os.path.join(self.tmp.name, "doc.pdf")
        with open(pdf, "wb") as f:
            f.write(ap.pdf_com_texto())
        texto = os.path.join(self.tmp.name, "texto.txt")
        with open(texto, "w") as f:
            f.write("texto bastante longo do documento de prova para passar do mínimo")
        gancho = os.path.join(self.tmp.name, "gancho.sh")
        with open(gancho, "w") as f:
            f.write(f'ls -A "{self.pasta}" >> "{self.log}.durante"\n')
        self.env.update(STUB_MIDIA_ARQUIVO=pdf, STUB_PDF_TEXTO=texto)
        self.escreve(self.mensagens, {"mensagens": [mensagem(0, "", 3, anexos=[{**ANEXO, "tipo": "document"}]),
                                                    mensagem(1, "@111 resume isso", 2)]})
        r = self.tick(STUB_GANCHO_RUN=gancho)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("--image", self.runs()[0])
        self.assertIn("não abra páginas", self.runs()[0])
        with open(self.log + ".durante") as f:
            self.assertIn(".atento-anexos-em-consulta", f.read())
        self.assertFalse(os.path.exists(self.marca))

    def test_tick_morto_no_meio_da_consulta_deixa_o_arquivo_e_o_proximo_tick_o_varre(self):
        import signal
        import time
        self.env["STUB_RUN_DEMORA_S"] = "20"
        p = subprocess.Popen([sys.executable, "-m", "atento", "tick", "--agora", AGORA.isoformat()],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=RAIZ, env=self.env)
        try:
            for _ in range(150):
                time.sleep(0.1)
                if os.path.exists(self.marca) and os.path.exists(os.path.join(self.anexos_dir, "anexo-1.png")):
                    break
            else:
                self.fail("o Tick não chegou à consulta")
            p.send_signal(signal.SIGKILL)  # o agendador matou o Tick: o `finally` não roda
            p.communicate()
        finally:
            if p.poll() is None:
                p.kill()
        self.assertTrue(os.path.exists(self.marca))
        self.assertTrue(os.path.exists(os.path.join(self.anexos_dir, "anexo-1.png")))
        self.env.pop("STUB_RUN_DEMORA_S")
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(self.marca))
        self.assertEqual(os.listdir(self.anexos_dir), [])

    def test_pasta_de_anexos_sem_permissao_de_um_grupo_nao_derruba_o_comando_nem_os_outros(self):
        outro = os.path.join(self.home, "estado", "outro", "anexos")
        os.makedirs(outro)
        with open(os.path.join(outro, "anexo-1.png"), "w") as f:
            f.write("x")
        os.chmod(outro, 0o500)
        try:
            r = self.tick()
        finally:
            os.chmod(outro, 0o700)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("grupo outro: não apagou anexo-1.png", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(len(self.runs()), 1)  # o Grupo de verdade rodou


if __name__ == "__main__":
    unittest.main()

