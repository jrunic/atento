"""O comando `repetir-dia` inteiro, com o malote e o Paseo falsos: lê o dia, mostra o que decidiria e não escreve nada."""
import datetime
import hashlib
import json
import os
import subprocess
import sys
import unittest

from test_ponta_a_ponta import BIN, RAIZ, TOML, Base

DIA = "2026-12-14"
INI = int(datetime.datetime(2026, 12, 14, 3, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)  # 00:00 em -3
MIN = 60000


def mensagem(i, texto, minuto, autor="a1", **extra):
    return {"id": f"m{i}", "autorId": autor, "conteudo": texto, "direcao": "recebida",
            "ocorridaEm": INI + int(minuto * MIN), "citacao": None, **extra}


def arvore(raiz):
    """Cada arquivo da árvore com o hash do conteúdo: o que existe e o que mudou."""
    achado = {}
    for pasta, _, nomes in os.walk(raiz):
        for n in nomes:
            c = os.path.join(pasta, n)
            with open(c, "rb") as f:
                achado[os.path.relpath(c, raiz)] = hashlib.sha256(f.read()).hexdigest()
    return achado


class RepetirDia(Base, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.arquivo = os.path.join(self.home, "configuracao", "teste.toml")
        self.escreve(self.mensagens, {"mensagens": [
            mensagem(0, "@111 de ontem", -30), mensagem(1, "@111 bom dia", 120), mensagem(2, "conversa", 121),
            mensagem(3, "@111 mais uma", 600), mensagem(4, "outra persona, oi", 700, autor="a2")]})
        self.escreve(self.decisao, {"respostas": [{"ref": 1, "texto": "olá", "base": "conversa", "motivo": "x"}],
                                    "silencio": []})

    def repetir(self, *args, **env):
        return subprocess.run([sys.executable, "-m", "atento", "repetir-dia", self.arquivo, "--dia", DIA, *args],
                              capture_output=True, text=True, cwd=RAIZ, env={**self.env, **env})

    def outro(self, nome, extra=""):
        caminho = os.path.join(self.home, "configuracao", nome)
        with open(caminho, "w") as f:
            f.write(TOML.format(pasta=self.pasta, extra=extra))
        return caminho

    def test_repete_o_dia_com_modelo_e_mostra_candidatas_decisao_e_configuracao(self):
        r = self.repetir()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nada foi enviado.", r.stdout)
        self.assertIn("Candidatas: 3 (responde 3", r.stdout)
        self.assertIn("02:00 marcacao -> responde «olá»", r.stdout)
        self.assertIn("«@111 bom dia»", r.stdout)
        self.assertIn("Configuração (início do hash): arquivo ", r.stdout)
        self.assertNotIn("ausente", r.stdout)  # configuração, regras e contexto existem e têm hash
        self.assertIn("a repetição faz 3 consulta(s) ao modelo", r.stderr)
        c = self.chamadas()
        self.assertEqual(c.count("malote participantes --conversa c1 --json"), 1)  # os nomes, uma vez no dia
        self.assertIn("paseo workspace ls --background --json", c)
        self.assertEqual(len([x for x in c.splitlines() if x.startswith("paseo run")]), 3)
        self.assertIn("--label atento-repeticao=teste", c)

    def test_dia_de_duas_mil_mensagens_roda_sem_modelo_em_menos_de_dez_segundos_e_com_chamadas_fixas(self):
        import time
        # 2.000 mensagens = quatro páginas cheias de 500 e uma quinta, vazia, porque o total é múltiplo da página
        msgs = [mensagem(i, "@111 oi" if i % 50 == 0 else "conversa", i * 0.7) for i in range(2000)]
        self.escreve(self.mensagens, {"mensagens": msgs})
        t0 = time.monotonic()
        r = self.repetir("--sem-modelo", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertEqual(json.loads(r.stdout)["base"]["mensagens_lidas"], 2000)
        c = self.chamadas().splitlines()
        self.assertEqual(len([x for x in c if x.startswith("malote mensagens")]), 5)
        self.assertEqual(len([x for x in c if x.startswith("malote detalhar")]), 1)
        self.assertEqual(len(c), 6)  # nada além da verificação do Grupo e das cinco páginas

    def test_a_leitura_traz_o_dia_pelo_intervalo_e_a_janela_do_primeiro_passo(self):
        self.repetir("--sem-modelo")
        leituras = [x for x in self.chamadas().splitlines() if x.startswith("malote mensagens")]
        self.assertEqual(len(leituras), 1)
        # 00:00 em -3 é 03:00Z; a Janela de 60 minutos começa às 02:00Z; o fim é 03:00Z do dia seguinte
        self.assertIn("--desde 2026-12-14T02:00:00Z --ate 2026-12-15T03:00:00Z --ordem cronologica", leituras[0])

    def test_nunca_envia_nem_toca_no_que_o_grupo_guarda(self):
        os.makedirs(os.path.dirname(self.estado))
        self.escreve(self.estado, {"cursor": {"marcador": "m0", "em_ms": 1}, "vistas": ["m1"]})
        with open(self.trilha, "w") as f:
            f.write('{"evento": "resposta"}\n')
        with open(os.path.join(self.home, "estado", ".limite-total.json"), "w") as f:
            f.write("[1]")
        alternativa = self.outro("alt.toml", 'gatilhos = ["marcacao"]')
        antes = (arvore(self.home), arvore(self.pasta))
        for args in ([], ["--sem-modelo"], ["--alternativa", alternativa], ["--sem-modelo", "--alternativa", alternativa]):
            with self.subTest(args=args):
                r = self.repetir(*args)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual((arvore(self.home), arvore(self.pasta)), antes)
        c = self.chamadas()
        for proibido in ("malote enviar", "malote envio", "malote chegadas"):
            self.assertNotIn(proibido, c)

    def test_sem_estado_nenhum_a_repeticao_nao_cria_o_diretorio_de_estado(self):
        self.repetir()
        self.assertFalse(os.path.exists(os.path.join(self.home, "estado")))

    def test_sem_modelo_nao_chama_o_paseo_nem_le_os_participantes(self):
        r = self.repetir("--sem-modelo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("sem consulta", r.stdout)
        self.assertNotIn("paseo", self.chamadas())
        self.assertNotIn("participantes", self.chamadas())

    def test_dia_sem_mensagem_recusa_antes_de_consultar(self):
        self.escreve(self.mensagens, {"mensagens": [mensagem(0, "@111 de ontem", -30)]})
        r = self.repetir()
        self.assertEqual(r.returncode, 1)
        self.assertIn("o Acervo não tem mensagens neste dia", r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertNotIn("paseo", self.chamadas())

    def test_parada_recusa_o_modelo_e_deixa_o_sem_modelo(self):
        os.makedirs(os.path.join(self.home, "estado"))
        open(os.path.join(self.home, "estado", "PARAR"), "w").close()
        r = self.repetir()
        self.assertEqual(r.returncode, 1)
        self.assertIn("Parada de Emergência", r.stderr)
        self.assertNotIn("paseo run", self.chamadas())
        self.assertEqual(self.repetir("--sem-modelo").returncode, 0)

    def test_alternativa_de_outro_grupo_e_recusada_antes_de_ler_o_malote(self):
        outro = self.outro("outro.toml")
        with open(outro) as f:
            texto = f.read().replace('conversa_id = "c1"', 'conversa_id = "c9"')
        with open(outro, "w") as f:
            f.write(texto)
        r = self.repetir("--alternativa", outro)
        self.assertEqual(r.returncode, 1)
        self.assertIn("conversa_id", r.stderr)
        self.assertNotIn("malote", self.chamadas())

    def test_alternativa_mostra_as_duas_colunas_e_onde_divergem(self):
        alt = self.outro("alt.toml", 'gatilhos = ["nome"]')
        r = self.repetir("--sem-modelo", "--alternativa", alt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("== Base ==", r.stdout)
        self.assertIn("== Alternativa ==", r.stdout)
        self.assertIn("Candidatas só na base: 2", r.stdout)       # as duas marcações do dia: a alternativa só liga o nome
        self.assertIn("Candidatas só na alternativa: 0", r.stdout)
        self.assertIn("«outra persona, oi»", r.stdout)             # a que as duas apontam
        self.assertEqual(len([x for x in self.chamadas().splitlines() if x.startswith("malote mensagens")]), 1)

    def test_json_traz_o_relato_inteiro(self):
        r = self.repetir("--sem-modelo", "--json")
        d = json.loads(r.stdout)
        self.assertEqual((d["dia"], d["grupo"], d["fuso"], d["limite"]), (DIA, "teste", -3, 6))
        self.assertEqual(len(d["base"]["candidatas"]), 3)
        self.assertEqual(set(d["configuracao"]), {"arquivo", "regras", "contexto"})
        self.assertIsNone(d["alternativa"])

    def test_o_dia_e_o_do_fuso_do_grupo_e_a_opcao_o_troca(self):
        # 02:30Z é 23:30 do dia 13 no fuso -3 e 22:30 do dia 13 em -4; 03:30Z é 00:30 do dia 14 em -3 e 23:30 em -4
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, "@111 na virada", 30), mensagem(2, "@111 antes", -30)]})
        r = self.repetir("--sem-modelo", "--json")
        self.assertEqual([c["id"] for c in json.loads(r.stdout)["base"]["candidatas"]], ["m1"])
        r = self.repetir("--sem-modelo", "--json", "--fuso", "-4")  # o dia 14 em -4 começa às 04:00Z
        self.assertEqual(r.returncode, 1)
        self.assertIn("o Acervo não tem mensagens neste dia", r.stderr)

    def test_leitura_que_falha_nao_deixa_relato_parcial(self):
        r = self.repetir(STUB_MENSAGENS_ERRO="texto secreto")
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertNotIn("secreto", r.stderr)

    def test_workspace_que_nao_e_a_pasta_do_grupo_recusa_antes_do_modelo(self):
        self.escreve(self.workspaces, [{"workspaceId": "wks_1", "cwd": "/outra/pasta"}])
        r = self.repetir()
        self.assertEqual(r.returncode, 1)
        self.assertIn("não é a pasta do Grupo", r.stderr)
        self.assertNotIn("paseo run", self.chamadas())

    def test_nao_arquiva_agente_do_tick(self):
        r = self.repetir(STUB_AGENTES_ATENTO="agente-do-tick", STUB_AGENTES_REPETICAO="agente-da-repeticao")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = self.chamadas()
        self.assertIn("agent archive --force agente-da-repeticao", c)
        self.assertNotIn("agente-do-tick", c)

    def test_a_leitura_cobre_a_maior_janela_das_duas_configuracoes(self):
        alt = self.outro("alt.toml", "janela_min = 120")
        self.repetir("--sem-modelo", "--alternativa", alt)
        leitura = [x for x in self.chamadas().splitlines() if x.startswith("malote mensagens")][0]
        self.assertIn("--desde 2026-12-14T01:00:00Z", leitura)

    def test_conversa_que_nao_e_o_grupo_do_endereco_recusa_antes_de_ler(self):
        r = self.repetir(STUB_ENDERECO="outro@g.us")
        self.assertEqual(r.returncode, 1)
        self.assertIn("não é o Grupo configurado", r.stderr)
        self.assertNotIn("malote mensagens", self.chamadas())

    def test_consulta_que_falha_sai_com_relato_e_codigo_1(self):
        r = self.repetir(STUB_PASEO_RC="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("sem decisão 3", r.stdout)
        self.assertIn("paseo run saiu 1", r.stdout)
        self.assertNotIn("falha simulada", r.stdout + r.stderr)  # a saída do Paseo não vai ao relato

    def test_parada_do_grupo_tambem_recusa_o_modelo_antes_de_comecar(self):
        os.makedirs(os.path.join(self.home, "estado", "teste"))
        open(os.path.join(self.home, "estado", "teste", "PARAR"), "w").close()
        r = self.repetir()
        self.assertEqual(r.returncode, 1)
        self.assertIn("Parada de Emergência", r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertNotIn("malote", self.chamadas())  # recusou antes de ler o malote

    def test_leitura_que_falha_na_segunda_pagina_nao_deixa_relato_parcial(self):
        msgs = [mensagem(i, "conversa", i * 0.1) for i in range(600)]
        self.escreve(self.mensagens, {"mensagens": msgs})
        r = self.repetir("--sem-modelo", STUB_MENSAGENS_ERRO_ANTES="falha na segunda")
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertEqual(len([x for x in self.chamadas().splitlines() if x.startswith("malote mensagens")]), 2)

    def test_o_texto_e_o_json_dizem_o_mesmo(self):
        texto = self.repetir("--sem-modelo").stdout
        d = json.loads(self.repetir("--sem-modelo", "--json").stdout)
        base = d["base"]
        self.assertIn(f"Candidatas: {base['totais']['candidatas']} (", texto)
        self.assertIn(f"Mensagens lidas no dia: {base['mensagens_lidas']} ", texto)
        for c in base["candidatas"]:
            self.assertIn(f"«{c['mensagem']}»", texto)
            self.assertIn(c["tipo"], texto)
        for linha in d["divergencias_do_tick"]:
            self.assertIn(linha, texto)

    def test_o_relato_declara_onde_difere_do_tick(self):
        r = self.repetir("--sem-modelo")
        self.assertIn("Diferenças em relação ao Tick:", r.stdout)
        self.assertIn("os Limites do Grupo e Total não cortam", r.stdout)
        self.assertGreaterEqual(len(json.loads(self.repetir("--sem-modelo", "--json").stdout)["divergencias_do_tick"]), 6)

    def test_passo_maior_que_a_janela_e_recusado_antes_de_ler_o_malote(self):
        r = self.repetir("--passo", "61")
        self.assertEqual(r.returncode, 1)
        self.assertIn("maior que a Janela", r.stderr)
        self.assertNotIn("malote", self.chamadas())

    def test_passo_invalido_e_recusado(self):
        r = self.repetir("--passo", "0")
        self.assertEqual(r.returncode, 2)

    def test_dia_mal_escrito_e_recusado_sem_ler_o_malote(self):
        r = subprocess.run([sys.executable, "-m", "atento", "repetir-dia", self.arquivo, "--dia", "14/12/2026"],
                           capture_output=True, text=True, cwd=RAIZ, env=self.env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("AAAA-MM-DD", r.stderr)


if __name__ == "__main__":
    unittest.main()
