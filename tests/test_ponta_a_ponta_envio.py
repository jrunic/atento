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
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "parado=emergencia", ""))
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
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "parado=emergencia"))

    def test_sem_parada_o_estado_ilegivel_continua_sendo_erro(self):
        os.makedirs(os.path.dirname(self.estado), exist_ok=True)
        with open(self.estado, "w") as f:
            f.write("{não é json")
        self.assertEqual(self.tick().returncode, 1)

    def test_remover_o_arquivo_religa_e_a_retomada_descarta_o_que_veio_antes(self):
        parar = os.path.join(os.path.dirname(self.estado), "PARAR")
        self.cria(parar)
        self.assertEqual(self.tick().stdout.strip(), "parado=emergencia")
        os.remove(parar)
        r = self.tick()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("paseo run", self.chamadas())
        with open(self.trilha) as f:
            self.assertIn("retomada da parada", f.read())


if __name__ == "__main__":
    unittest.main()
