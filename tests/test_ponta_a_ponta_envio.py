"""Parada de Emergência e Envio, com o programa inteiro e o malote e o Paseo falsos."""
import os
import unittest

from test_ponta_a_ponta import AGORA_MS, Base, mensagem


class ParadaDeEmergencia(Base, unittest.TestCase):
    def cria(self, caminho):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        open(caminho, "w").close()

    def global_(self):
        return os.path.join(self.home, "estado", "PARAR")

    def test_parada_do_grupo_sai_0_com_a_linha_e_nao_fala_com_o_malote_nem_com_o_modelo(self):
        self.cria(os.path.join(os.path.dirname(self.estado), "PARAR"))
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "parado=emergencia grupo=teste", ""))
        c = self.chamadas()
        self.assertNotIn("malote", c)
        self.assertNotIn("paseo run", c)

    def test_parada_global_para_o_grupo(self):
        self.cria(self.global_())
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "parado=emergencia"))
        self.assertNotIn("paseo run", self.chamadas())

    def test_parada_global_vence_configuracao_com_erro(self):
        self.escreve_config("enviar = \"false\"")
        self.cria(self.global_())
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "parado=emergencia"))

    def test_parada_vence_estado_ilegivel(self):
        os.makedirs(os.path.dirname(self.estado), exist_ok=True)
        with open(self.estado, "w") as f:
            f.write("{não é json")
        self.cria(os.path.join(os.path.dirname(self.estado), "PARAR"))
        r = self.tick()
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "parado=emergencia grupo=teste"))

    def test_sem_parada_o_estado_ilegivel_continua_sendo_erro(self):
        os.makedirs(os.path.dirname(self.estado), exist_ok=True)
        with open(self.estado, "w") as f:
            f.write("{não é json")
        self.assertEqual(self.tick().returncode, 1)

    def test_remover_o_arquivo_religa_e_a_retomada_descarta_o_que_veio_antes(self):
        parar = os.path.join(os.path.dirname(self.estado), "PARAR")
        self.cria(parar)
        self.assertEqual(self.tick().stdout.strip(), "parado=emergencia grupo=teste")
        os.remove(parar)
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("paseo run", self.chamadas())
        with open(self.trilha) as f:
            self.assertIn("retomada da parada", f.read())


class EnvioDeVerdade(Base, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.escreve_config('enviar = true\nconfiguracao_envio = "conta-x"')
        self.envios = self.log + ".envios"

    def linhas_de_envio(self):
        if not os.path.exists(self.envios):
            return []
        with open(self.envios) as f:
            return f.read().splitlines()

    def test_resposta_sai_pelo_malote_com_identificador_uuid_e_o_estado_e_conferido(self):
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        c = self.chamadas()
        self.assertIn("malote enviar --configuracao conta-x --para grupo@g.us --identificador ", c)
        self.assertIn("malote envio estado ", c)
        self.assertEqual(len(self.linhas_de_envio()), 1)
        self.assertTrue(self.linhas_de_envio()[0].endswith("|olá"))
        self.assertIn('"enviadas": 1', r.stdout)
        self.assertNotIn("olá", r.stdout + r.stderr)  # saída: contagens, nunca texto

    def test_estado_depois_do_pedido_nao_guarda_texto_nem_mensagem(self):
        self.tick()
        with open(self.estado) as f:
            estado = f.read()
        self.assertNotIn("olá", estado)
        self.assertNotIn("@111", estado)

    def test_segundo_tick_nao_pede_de_novo(self):
        self.tick()
        self.tick()
        self.assertEqual(len(self.linhas_de_envio()), 1)
        self.assertEqual(self.chamadas().count("malote enviar"), 1)

    def test_falha_transitoria_sai_1_sem_texto_e_o_tick_seguinte_reenvia_o_mesmo(self):
        r = self.tick(STUB_ENVIAR_RC="5")
        self.assertEqual(r.returncode, 1)
        self.assertIn("malote enviar saiu 5", r.stderr)
        self.assertNotIn("secreto", r.stderr + r.stdout)  # a saída do malote nunca entra no erro
        self.assertNotIn("olá", r.stderr + r.stdout)
        r2 = self.tick()
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(len(self.linhas_de_envio()), 1)
        self.assertEqual(self.chamadas().count("paseo run"), 1)  # sem nova consulta ao modelo

    def test_falha_permanente_nao_repete_e_nao_leva_a_saida_do_malote_no_erro(self):
        r = self.tick(STUB_ENVIAR_RC="3")
        self.assertEqual(r.returncode, 1)
        self.assertIn("malote enviar saiu 3", r.stderr)
        self.assertNotIn("secreto", r.stderr + r.stdout)
        self.tick()
        self.assertEqual(self.chamadas().count("malote enviar"), 1)

    def test_pendente_fica_a_confirmar_e_e_reconsultado_no_tick_seguinte(self):
        self.tick(STUB_ESTADO_DO_ENVIO="pendente")
        with open(self.estado) as f:
            self.assertIn("a_confirmar", f.read())
        self.tick(STUB_ESTADO_DO_ENVIO="enviado")
        self.assertGreaterEqual(self.chamadas().count("malote envio estado"), 2)

    def test_resposta_do_estado_sem_o_campo_conta_como_pendente(self):
        r = self.tick(STUB_ENVIO_SEM_CAMPO="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.estado) as f:
            self.assertIn("a_confirmar", f.read())

    def test_envio_falhou_no_malote_sai_1(self):
        r = self.tick(STUB_ESTADO_DO_ENVIO="falhou")
        self.assertEqual(r.returncode, 1)
        self.assertIn("falhou", r.stderr)

    def test_resposta_que_comecaria_com_dois_hifens_nao_chega_ao_malote(self):
        self.escreve(self.decisao, {"respostas": [{"ref": 1, "texto": "--oi", "base": "conversa", "motivo": "x"}],
                                    "silencio": []})
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("malote enviar", self.chamadas())
        with open(self.trilha) as f:
            self.assertIn("texto começa com --", f.read())

    def test_sem_a_chave_nenhum_pedido_mesmo_com_candidata(self):
        self.escreve_config("")
        self.tick()
        self.assertNotIn("malote enviar", self.chamadas())
        self.assertEqual(self.linhas_de_envio(), [])

    def test_enviar_com_texto_aborta_antes_de_ler_qualquer_coisa(self):
        self.escreve_config('enviar = "false"\nconfiguracao_envio = "conta-x"')
        r = self.tick()
        self.assertEqual(r.returncode, 1)
        self.assertIn("true ou false", r.stderr)
        self.assertEqual(self.chamadas(), "")

    def test_a_cli_nao_aceita_opcao_de_enviar(self):
        import subprocess, sys
        r = subprocess.run([sys.executable, "-m", "atento", "tick", "--enviar"], capture_output=True, text=True,
                           env=self.env, cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
        self.assertEqual(r.returncode, 2)

    def test_mencao_desconhecida_vai_para_a_trilha_e_nao_para_o_log(self):
        self.escreve(self.mensagens, {"mensagens": [mensagem(1, "@5500000000002 oi", 2)]})
        r = self.tick()
        with open(self.trilha) as f:
            self.assertIn("mencao_desconhecida", f.read())
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))  # Tick ocioso: o log do job fica vazio

    def test_parada_criada_com_o_envio_ligado_nao_deixa_sair_nada(self):
        os.makedirs(os.path.dirname(self.estado), exist_ok=True)
        open(os.path.join(os.path.dirname(self.estado), "PARAR"), "w").close()
        r = self.tick()
        self.assertEqual(r.stdout.strip(), "parado=emergencia grupo=teste")
        self.assertEqual(self.linhas_de_envio(), [])


class DubleDoMalote(Base, unittest.TestCase):
    """O malote falso modela o real: um Envio por identificador, UUID obrigatório, conteúdo diferente recusado."""
    UUID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    def enviar(self, ident, texto):
        import subprocess
        return subprocess.run(["malote", "enviar", "--configuracao", "conta-x", "--para", "grupo@g.us",
                               "--identificador", ident, "--texto", texto], capture_output=True, text=True, env=self.env)

    def test_repetir_o_mesmo_pedido_nao_cria_segundo_envio(self):
        self.assertEqual(self.enviar(self.UUID, "olá").returncode, 0)
        self.assertEqual(self.enviar(self.UUID, "olá").returncode, 0)
        with open(self.log + ".envios") as f:
            self.assertEqual(len(f.read().splitlines()), 1)

    def test_mesmo_identificador_com_texto_diferente_e_recusado(self):
        self.enviar(self.UUID, "olá")
        self.assertEqual(self.enviar(self.UUID, "outro").returncode, 6)

    def test_identificador_que_nao_e_uuid_e_recusado(self):
        self.assertEqual(self.enviar("abc", "olá").returncode, 6)

    def test_chamada_sem_a_conta_explicita_e_recusada(self):
        import subprocess
        r = subprocess.run(["malote", "enviar", "--para", "grupo@g.us", "--identificador", self.UUID, "--texto", "x"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 6)


if __name__ == "__main__":
    unittest.main()
