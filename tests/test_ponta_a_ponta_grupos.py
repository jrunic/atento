"""O programa inteiro com dois Grupos, o malote e o Paseo falsos: isolamento, Perfis, conflito, workspace, Parada,
Limite Total e marcador expirado."""
import json
import os
import unittest

from test_ponta_a_ponta import AGORA_MS, TOML, Base, mensagem


class DoisGrupos(Base, unittest.TestCase):
    """O Grupo `teste` (conversa c1) e o Grupo `outro` (conversa c2), com pastas e workspaces próprios.
    Em ordem alfabética `outro.toml` vem antes de `teste.toml`."""

    def setUp(self):
        super().setUp()
        t = self.tmp.name
        self.pasta2 = os.path.join(t, "pasta-do-outro")
        os.makedirs(self.pasta2)
        for nome, texto in (("regras.md", "regra-do-outro"), ("CONTEXTO.md", "contexto-do-outro")):
            with open(os.path.join(self.pasta2, nome), "w") as f:
                f.write(texto)
        self.mensagens2, self.chegadas2, self.decisao2 = (os.path.join(t, n) for n in
                                                          ("mensagens2.json", "chegadas2.json", "decisao2.json"))
        self.escreve(self.mensagens2, {"mensagens": [mensagem(1, "@111 oi do outro", 2, id="n1")]})
        self.escreve(self.chegadas2, {"chegadas": [{"tipo": "mensagem", "mensagemId": "n1"}],
                                      "proximo": "n1", "ultima": True})
        self.escreve(self.decisao2, {"respostas": [{"ref": 1, "texto": "resposta do outro", "base": "conversa",
                                                    "motivo": "x"}], "silencio": []})
        self.escreve(self.workspaces, [{"workspaceId": "wks_1", "cwd": self.pasta},
                                       {"workspaceId": "wks_2", "cwd": self.pasta2}])
        self.env.update({"STUB_ENDERECO_C2": "outro@g.us", "STUB_MENSAGENS_C2": self.mensagens2,
                         "STUB_CHEGADAS_C2": self.chegadas2, "STUB_DECISAO_OUTRO": self.decisao2})
        self.estado2 = os.path.join(self.home, "estado", "outro", "estado.json")
        self.trilha2 = os.path.join(self.home, "estado", "outro", "decisoes.jsonl")
        self.escreve_config2()

    def escreve_config2(self, extra="", pasta=None, **troca):
        texto = TOML.format(pasta=pasta or self.pasta2, extra=extra)
        pares = {'nome = "teste"': 'nome = "outro"', 'conversa_id = "c1"': 'conversa_id = "c2"',
                 'endereco = "grupo@g.us"': 'endereco = "outro@g.us"', 'workspace = "wks_1"': 'workspace = "wks_2"',
                 **troca}
        for a, b in pares.items():
            self.assertIn(a, texto)
            texto = texto.replace(a, b)
        with open(os.path.join(self.home, "configuracao", "outro.toml"), "w") as f:
            f.write(texto)

    def le(self, caminho):
        with open(caminho) as f:
            return f.read()

    def linhas_de_run(self):
        """Cada chamada `paseo run`, com o pedido inteiro (o pedido tem várias linhas)."""
        chamadas, atual = [], None
        for linha in self.chamadas().splitlines():
            if linha.startswith(("paseo ", "malote ")):
                atual = [linha] if linha.startswith("paseo run") else None
                if atual:
                    chamadas.append(atual)
            elif atual is not None:
                atual.append(linha)
        return ["\n".join(c) for c in chamadas]

    def cria(self, caminho):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        open(caminho, "w").close()

    ENVIA = 'enviar = true\nconfiguracao_envio = "conta-x"\n'


class UmTickDoisGrupos(DoisGrupos):
    def test_cada_grupo_avalia_so_o_seu_e_nada_de_um_aparece_no_outro(self):
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.chamadas().count("paseo workspace ls --background --json"), 1)  # uma listagem por Tick, com os de fundo
        linhas = [json.loads(l) for l in r.stdout.splitlines()]
        self.assertEqual([l["grupo"] for l in linhas], ["outro", "teste"])
        run_outro, run_teste = self.linhas_de_run()
        self.assertIn("--label atento=outro", run_outro)
        self.assertIn("--workspace wks_2", run_outro)
        self.assertIn("--label atento=teste", run_teste)
        self.assertIn("--workspace wks_1", run_teste)
        self.assertIn("regra-do-outro", run_outro)
        self.assertNotIn("regra-do-outro", run_teste)
        self.assertNotIn("contexto-do-outro", run_teste)
        self.assertNotIn("oi do outro", run_teste)
        self.assertNotIn("@111 oi", run_outro.replace("@111 oi do outro", ""))  # a pergunta do teste não vai ao outro
        e1, e2 = self.le(self.estado), self.le(self.estado2)
        self.assertNotIn("n1", e1)
        self.assertNotIn('"m1"', e2)
        t1, t2 = self.le(self.trilha), self.le(self.trilha2)
        self.assertIn('"texto": "olá"', t1)
        self.assertNotIn("resposta do outro", t1)
        self.assertIn("resposta do outro", t2)
        self.assertNotIn('"texto": "olá"', t2)

    def test_perfis_diferentes_a_mesma_frase_provoca_um_grupo_e_o_outro_nao(self):
        frase = "oi persona, tudo bem?"
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, frase, 2)]})
        self.escreve(self.mensagens2, {"mensagens": [mensagem(1, frase, 2, id="n1")]})
        self.escreve_config2(extra='gatilhos = ["marcacao"]')
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        runs = self.linhas_de_run()
        self.assertEqual(len(runs), 1)
        self.assertIn("--label atento=teste", runs[0])


class FalhaIsolada(DoisGrupos):
    def test_erro_de_leitura_num_grupo_nao_derruba_o_outro(self):
        r = self.tick(STUB_MENSAGENS_ERRO_C1="TEXTO-SECRETO")
        self.assertEqual(r.returncode, 1)
        self.assertIn("grupo teste", r.stderr)
        self.assertNotIn("TEXTO-SECRETO", r.stdout + r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)
        self.assertIn("--label atento=outro", self.linhas_de_run()[0])
        self.assertIn("resposta do outro", self.le(self.trilha2))

    def test_arquivo_de_configuracao_com_chave_errada_e_so_daquele_grupo(self):
        self.escreve_config2(extra='gatilho = ["nome"]')
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("outro.toml", r.stderr)
        self.assertIn("gatilho", r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)
        self.assertIn("--label atento=teste", self.linhas_de_run()[0])
        self.assertNotIn("--conversa c2", self.chamadas())


class Conflitos(DoisGrupos):
    def test_cada_campo_repetido_aborta_tudo_sem_falar_com_o_malote_nem_com_o_paseo(self):
        casos = {"nome": {'nome = "outro"': 'nome = "TESTE"'}, "endereco": {'endereco = "outro@g.us"': 'endereco = "grupo@g.us"'},
                 "conversa_id": {'conversa_id = "c2"': 'conversa_id = "c1"'}, "workspace": {'workspace = "wks_2"': 'workspace = "wks_1"'}}
        for campo, troca in casos.items():
            with self.subTest(campo=campo):
                self.escreve_config2(**troca)
                r = self.tick()
                self.assertEqual((r.returncode, r.stdout), (1, ""))
                self.assertIn(f"conflito entre Grupos: outro.toml e teste.toml repetem `{campo}`", r.stderr)
                self.assertEqual(self.chamadas(), "")
        with self.subTest(campo="pasta"):
            self.escreve_config2(pasta=os.path.join(self.pasta, "dentro"))
            r = self.tick()
            self.assertEqual((r.returncode, r.stdout), (1, ""))
            self.assertIn("`pasta`", r.stderr)
            self.assertEqual(self.chamadas(), "")

    def test_workspace_que_nao_e_a_pasta_do_grupo_falha_so_aquele_antes_do_malote(self):
        self.escreve(self.workspaces, [{"workspaceId": "wks_1", "cwd": self.pasta},
                                       {"workspaceId": "wks_2", "cwd": self.pasta}])
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("wks_2", r.stderr)
        self.assertNotIn("--conversa c2", self.chamadas())
        self.assertIn("--conversa c1", self.chamadas())

    def test_paseo_que_nao_lista_falha_todos_os_grupos(self):
        r = self.tick(STUB_WORKSPACES="/nao/existe.json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.count("grupo "), 2)
        self.assertNotIn("malote", self.chamadas())


class FalhasPorGrupo(DoisGrupos):
    """Cada Grupo falha por conta própria, e o outro roda até o fim e grava o estado dele."""
    ENVIA_B = 'enviar = true\nconfiguracao_envio = "conta-x"\n'

    def test_consulta_do_grupo_teste_falha_e_o_outro_envia_com_o_estado_gravado(self):
        self.escreve_config2(extra=self.ENVIA_B)
        r = self.tick(STUB_DECISAO_TESTE="/nao/existe.json")
        self.assertEqual(r.returncode, 1)
        self.assertIn("grupo teste", r.stderr)
        self.assertIn("paseo run saiu", r.stderr)
        envios = [l for l in self.chamadas().splitlines() if l.startswith("malote enviar")]
        self.assertEqual(len(envios), 1)
        self.assertIn("--para outro@g.us", envios[0])
        estado = json.loads(self.le(self.estado2))
        self.assertEqual((len(estado["enviados"]), estado["a_confirmar"], estado["decididas"]), (1, {}, {}))
        self.assertIn("ultimo_tick_ok_ms", estado)

    def test_prazo_estourado_de_um_grupo_nao_consome_o_do_outro(self):
        self.escreve_config("prazo_total_s = 0")
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("grupo teste", r.stderr)
        self.assertIn("prazo total", r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)
        self.assertIn("--label atento=outro", self.linhas_de_run()[0])

    def test_estado_ilegivel_de_um_grupo_e_so_dele(self):
        os.makedirs(os.path.dirname(self.estado))
        with open(self.estado, "w") as f:
            f.write("{não é json")
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("grupo teste: estado ilegível", r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)
        self.assertIn("resposta do outro", self.le(self.trilha2))

    def test_arquivo_de_configuracao_que_nao_e_utf8_e_so_daquele_grupo(self):
        with open(os.path.join(self.home, "configuracao", "outro.toml"), "wb") as f:
            f.write(b'nome = "caf\xe9"')
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("outro.toml", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)


class Parada(DoisGrupos):
    def test_parada_global_para_os_dois_e_imprime_uma_linha(self):
        self.cria(os.path.join(self.home, "estado", "PARAR"))
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "parado=emergencia", ""))
        self.assertNotIn("malote", self.chamadas())
        self.assertNotIn("paseo run", self.chamadas())
        for estado in (self.estado, self.estado2):
            self.assertIn("parado_em", self.le(estado))  # os dois ficam marcados para recomeçar do presente

    def test_parada_de_um_grupo_so_para_aquele_e_o_outro_responde(self):
        self.cria(os.path.join(self.home, "estado", "teste", "PARAR"))
        r = self.tick()
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        linhas = r.stdout.splitlines()
        self.assertIn("parado=emergencia grupo=teste", linhas)
        self.assertEqual(json.loads([l for l in linhas if l.startswith("{")][0])["grupo"], "outro")
        self.assertNotIn("--conversa c1", self.chamadas())
        self.assertEqual(len(self.linhas_de_run()), 1)

    def test_retomada_e_por_grupo(self):
        parar = os.path.join(self.home, "estado", "teste", "PARAR")
        self.cria(parar)
        self.tick()
        os.remove(parar)
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("retomada da parada", self.le(self.trilha))
        self.assertNotIn("retomada da parada", self.le(self.trilha2))


class LimiteTotal(DoisGrupos):
    def prepara(self, teto):
        self.escreve_config2(extra=self.ENVIA)
        self.escreve_config(self.ENVIA)
        with open(os.path.join(self.home, "configuracao", "atento.toml"), "w") as f:
            f.write(f"max_respostas_hora_total = {teto}\n")

    def envios(self):
        return [l for l in self.chamadas().splitlines() if l.startswith("malote enviar")]

    def test_o_segundo_grupo_e_cortado_pelo_total_antes_da_consulta_e_o_tick_sai_1(self):
        self.prepara(1)
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(self.envios()), 1)
        self.assertIn("grupo teste", r.stderr)
        self.assertIn("Limite Total", r.stderr)
        self.assertEqual(len(self.linhas_de_run()), 1)  # a Candidata cortada nem foi ao modelo
        self.assertIn("limite total", self.le(self.trilha))

    def test_tick_seguinte_com_o_total_ainda_cheio_e_sem_candidata_nova_sai_0_e_cala(self):
        self.prepara(1)
        self.tick()
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertEqual(len(self.envios()), 1)

    def test_dentro_do_teto_os_dois_enviam_e_sai_0(self):
        self.prepara(2)
        r = self.tick()
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(len(self.envios()), 2)

    def test_sem_o_arquivo_global_vale_doze(self):
        self.escreve_config2(extra=self.ENVIA)
        self.escreve_config(self.ENVIA)
        self.tick()
        self.assertEqual(self.le(os.path.join(self.home, "estado", ".limite-total.json")).count(","), 1)  # dois registros

    def test_arquivo_global_com_chave_errada_aborta_tudo(self):
        with open(os.path.join(self.home, "configuracao", "atento.toml"), "w") as f:
            f.write("max_resposta_hora_total = 1\n")
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("atento.toml", r.stderr)
        self.assertEqual(self.chamadas(), "")


class MarcadorExpirado(DoisGrupos):
    def test_marcador_expirado_num_grupo_reinicia_so_aquele(self):
        for estado in (self.estado, self.estado2):
            os.makedirs(os.path.dirname(estado), exist_ok=True)
            self.escreve(estado, {"cursor": {"marcador": "m0", "em_ms": AGORA_MS - 60000}})
        r = self.tick(STUB_CHEGADAS_RC_C2="8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("marcador expirado", self.le(self.trilha2))
        self.assertNotIn("marcador expirado", self.le(self.trilha))
