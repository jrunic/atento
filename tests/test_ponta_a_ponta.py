"""O programa inteiro (`python3 -m atento tick`) com o malote e o Paseo falsos. Sem rede, chave nem modelo."""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BIN = os.path.join(RAIZ, "tests", "fixtures", "bin")
AGORA = datetime.datetime(2026, 12, 14, 12, 0, tzinfo=datetime.timezone.utc)
AGORA_MS = int(AGORA.timestamp() * 1000)

TOML = """
nome = "teste"
conversa_id = "c1"
endereco = "grupo@g.us"
persona_nome = "Persona"
persona_tokens = ["111"]
persona_autores = ["p1"]
nome_regex = '\\bpersona\\b'
apresentacao = "Você é a Persona."
fuso_horas = -3
workspace = "wks_1"
pasta = "{pasta}"
regras = "regras.md"
provider = "prov-x"
modelo = "mod-y"
modo = "modo-z"
{extra}
[ambiente]
SEM_FERRAMENTAS = "1"
"""


def mensagem(i, texto, antes_min, **extra):
    return {"id": f"m{i}", "autorId": "a1", "conteudo": texto, "direcao": "recebida",
            "ocorridaEm": AGORA_MS - int(antes_min * 60000), "citacao": None, **extra}


class Base:
    """Cenário do programa inteiro: configuração, dublês e ambiente. Não tem testes; as classes de teste herdam dele."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.home = os.path.join(t, "home")
        os.makedirs(os.path.join(self.home, "configuracao"))
        self.pasta = os.path.join(t, "pasta-do-grupo")
        os.makedirs(self.pasta)
        for nome, texto in (("regras.md", "regra"), ("CONTEXTO.md", "contexto")):
            with open(os.path.join(self.pasta, nome), "w") as f:
                f.write(texto)
        self.log, self.mensagens, self.decisao, self.chegadas = (os.path.join(t, n) for n in
                                                                  ("chamadas.log", "mensagens.json", "decisao.json", "chegadas.json"))
        self.escreve_config()
        self.escreve(self.decisao, {"respostas": [{"ref": 1, "texto": "olá", "base": "conversa", "motivo": "x"}],
                                    "silencio": []})
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, "@111 oi", 2)]})
        self.escreve(self.chegadas, {"chegadas": [{"tipo": "mensagem", "mensagemId": "m1"}],
                                     "proximo": "m1", "ultima": True})
        open(self.log, "w").close()
        self.env = {**os.environ, "PYTHONPATH": os.path.join(RAIZ, "src"), "ATENTO_HOME": self.home,
                    "PATH": BIN + os.pathsep + os.environ["PATH"], "STUB_LOG": self.log,
                    "STUB_MENSAGENS": self.mensagens, "STUB_DECISAO": self.decisao,
                    "STUB_CHEGADAS": self.chegadas}
        self.estado = os.path.join(self.home, "estado", "teste", "estado.json")
        self.trilha = os.path.join(self.home, "estado", "teste", "decisoes.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def escreve(self, caminho, dado):
        with open(caminho, "w") as f:
            json.dump(dado, f)

    def escreve_config(self, extra=""):
        with open(os.path.join(self.home, "configuracao", "teste.toml"), "w") as f:
            f.write(TOML.format(pasta=self.pasta, extra=extra))

    def tick(self, **env):
        return subprocess.run([sys.executable, "-m", "atento", "tick", "--agora", AGORA.isoformat()],
                              capture_output=True, text=True, cwd=RAIZ, env={**self.env, **env})

    def chamadas(self):
        with open(self.log) as f:
            return f.read()

    def com_cursor_recente(self):
        os.makedirs(os.path.dirname(self.estado), exist_ok=True)
        self.escreve(self.estado, {"cursor": {"marcador": "m0", "em_ms": AGORA_MS - 60000}})


class PontaAPonta(Base, unittest.TestCase):
    def test_sem_chegada_nao_le_a_janela_nem_chama_o_modelo_e_nao_escreve_no_log(self):
        self.com_cursor_recente()
        self.escreve(self.chegadas, {"chegadas": [], "proximo": "m1", "ultima": True})
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertNotIn("malote mensagens", self.chamadas())
        self.assertNotIn("paseo run", self.chamadas())

    def test_provocacao_em_dry_run_decide_registra_e_nao_envia(self):
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        c = self.chamadas()
        self.assertIn("paseo run", c)
        self.assertNotIn("malote enviar", c)
        self.assertIn("paseo ls -g --label atento=teste", c)
        self.assertIn("paseo agent archive --force agente1", c)
        with open(self.trilha) as f:
            self.assertIn('"texto": "olá"', f.read())
        self.assertEqual(os.stat(self.trilha).st_mode & 0o777, 0o600)
        self.assertNotIn("olá", r.stdout + r.stderr)  # saída: contagens, nunca texto
        with open(self.estado) as f:
            self.assertNotIn("@111", f.read())  # estado: ids, nunca texto de mensagem

    def test_modelo_ambiente_e_modo_vem_da_configuracao_e_o_modelo_roda_fora_do_checkout(self):
        self.tick()
        linha = [l for l in self.chamadas().splitlines() if l.startswith("paseo run")][0]
        for esperado in ("--provider prov-x", "--model mod-y", "--workspace wks_1", "--mode modo-z",
                         "--env SEM_FERRAMENTAS=1", "--label atento=teste"):
            self.assertIn(esperado, linha)
        self.assertNotIn(f"[cwd={RAIZ}]", linha)

    def test_endereco_diferente_do_configurado_aborta_antes_de_ler(self):
        r = self.tick(STUB_ENDERECO="outro@g.us")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("malote chegadas", self.chamadas())

    def test_prazo_total_zerado_sai_1_dizendo_que_estourou(self):
        self.escreve_config("prazo_total_s = 0")
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("prazo total", r.stderr)

    def test_janela_no_limite_aborta_em_vez_de_perder_as_mais_recentes(self):
        self.escreve(self.mensagens, {"mensagens": [mensagem(i, "oi", 10) for i in range(500)]})
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("limite de 500", r.stderr)

    def test_diario_que_nunca_termina_aborta(self):
        self.escreve(self.chegadas, {"chegadas": [], "proximo": "p", "ultima": False})
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("não chegou ao fim", r.stderr)

    def test_marcador_expirado_reinicia_com_registro_e_sai_0(self):
        self.assertEqual(self.tick().returncode, 0)
        r = self.tick(STUB_CHEGADAS_RC="8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('"reiniciou": true', r.stdout)
        with open(self.trilha) as f:
            self.assertIn("marcador expirado", f.read())

    def test_estado_ilegivel_sai_1(self):
        os.makedirs(os.path.dirname(self.estado))
        with open(self.estado, "w") as f:
            f.write("{quebrado")
        self.assertEqual(self.tick().returncode, 1)

    def test_erro_do_malote_nunca_leva_a_saida_dele(self):
        r = self.tick(STUB_MENSAGENS_ERRO="TEXTO-SECRETO-DE-TERCEIRO")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("TEXTO-SECRETO-DE-TERCEIRO", r.stdout + r.stderr)
        self.assertIn("malote mensagens saiu 1", r.stderr)

    def test_texto_da_ultima_edicao_vale_sobre_o_original_mesmo_vazio(self):
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, "bom dia", 2, textoAtual="@111 agora sim")]})
        self.assertIn('"candidatas": 1', self.tick().stdout)
        self.setUp()
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, "@111 oi", 2, textoAtual="")]})
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout), (0, ""))  # legenda apagada: não provoca mais

    def test_varios_grupos_ainda_nao_e_suportado(self):
        with open(os.path.join(self.home, "configuracao", "outro.toml"), "w") as f:
            f.write(TOML.format(pasta=self.pasta, extra=""))
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("um Grupo por diretório", r.stderr)

    def test_resposta_do_malote_sem_o_campo_esperado_e_erro_claro(self):
        self.escreve(self.chegadas, {})
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("sem o campo esperado", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_pasta_sem_regras_e_erro_claro_e_nao_gasta_tentativa(self):
        os.remove(os.path.join(self.pasta, "regras.md"))
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("ilegíveis", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        with open(self.estado) as f:
            self.assertEqual(json.load(f).get("tentativas", {}), {})

    def test_o_malote_so_e_chamado_com_os_filtros_do_grupo_e_da_origem(self):
        self.tick()
        linha = [l for l in self.chamadas().splitlines() if l.startswith("malote chegadas --depois")][0]
        for esperado in ("--conversa c1", "--origem ao-vivo", "--tipo mensagem,edicao"):
            self.assertIn(esperado, linha)

    def test_primeiro_tick_avalia_a_provocacao_recente_mesmo_sem_chegada_no_diario(self):
        self.escreve(self.chegadas, {"chegadas": [], "proximo": "m1", "ultima": True})
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('"semeadas": 1', r.stdout)
        self.assertIn("paseo run", self.chamadas())

