"""O `repetir-dia` lê os nomes e as regras uma vez, antes da primeira consulta; o que muda depois não derruba
o dia, e a falha ao lê-los sai antes de qualquer consulta."""
import os
import unittest

import test_ponta_a_ponta_repetir_dia as base


class NomesERegrasUmaVez(base.RepetirDia):
    def gancho_apaga_regras(self):
        """Roda depois de cada consulta ao modelo e apaga as regras: a primeira consulta já as leu."""
        g = os.path.join(self.tmp.name, "gancho-regras.py")
        with open(g, "w") as f:
            f.write("import os\n"
                    f"c = {os.path.join(self.pasta, 'regras.md')!r}\n"
                    "if os.path.exists(c):\n    os.remove(c)\n")
        guia = os.path.join(self.tmp.name, "gancho-regras.sh")
        with open(guia, "w") as f:
            f.write(f"python3 {g}\n")
        return {"STUB_GANCHO_RUN": guia}

    def corridas(self):
        return [x for x in self.chamadas().splitlines() if x.startswith("paseo run")]

    def test_regras_que_somem_depois_da_primeira_consulta_nao_derrubam_o_dia(self):
        r = self.repetir(**self.gancho_apaga_regras())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Candidatas: 3", r.stdout)
        self.assertEqual(len(self.corridas()), 3)

    def test_o_relato_identifica_as_regras_que_as_consultas_usaram_e_nao_as_do_fim_do_dia(self):
        import hashlib
        import json
        original = open(os.path.join(self.pasta, "regras.md"), "rb").read()
        g = os.path.join(self.tmp.name, "reescreve.py")
        with open(g, "w") as f:
            f.write(f"open({os.path.join(self.pasta, 'regras.md')!r}, 'w').write('regras novas, de depois da leitura')\n")
        guia = os.path.join(self.tmp.name, "reescreve.sh")
        with open(guia, "w") as f:
            f.write(f"python3 {g}\n")
        r = self.repetir("--json", STUB_GANCHO_RUN=guia)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["configuracao"]["regras"], hashlib.sha256(original).hexdigest()[:12])

    def test_com_anexos_ligado_a_repeticao_nao_baixa_nem_entrega_arquivo_e_diz_que_nao_reproduz(self):
        import json
        self.escreve_config('anexos = ["imagem"]\n')
        r = self.repetir("--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("malote midia", self.chamadas())
        self.assertNotIn("--image", self.chamadas())
        divergencias = json.loads(r.stdout)["divergencias_do_tick"]
        self.assertTrue([d for d in divergencias if d.startswith("os anexos não se reproduzem")])

    def test_o_mesmo_com_a_alternativa(self):
        alt = self.outro("alternativa.toml", "debounce_s = 30\n")
        r = self.repetir("--alternativa", alt, **self.gancho_apaga_regras())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.corridas()), 6)

    def test_lista_de_participantes_vazia_se_le_uma_vez_no_dia(self):
        r = self.repetir(STUB_PARTICIPANTES_JSON='{"presenca": {"presentes": []}}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.chamadas().count("malote participantes --conversa c1 --json"), 1)

    def test_falha_nos_participantes_sai_1_sem_nenhuma_consulta_e_diz_o_motivo(self):
        r = self.repetir(STUB_PARTICIPANTES_RC="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("participantes", r.stderr)
        self.assertEqual(self.corridas(), [])

    def test_regras_ilegiveis_desde_o_inicio_saem_1_sem_nenhuma_consulta(self):
        os.remove(os.path.join(self.pasta, "regras.md"))
        r = self.repetir()
        self.assertEqual(r.returncode, 1)
        self.assertIn("regras ou contexto do Grupo ilegíveis", r.stderr)
        self.assertEqual(self.corridas(), [])

    def test_sem_modelo_nao_exige_regras_legiveis_nem_participantes(self):
        os.remove(os.path.join(self.pasta, "regras.md"))
        r = self.repetir("--sem-modelo", STUB_PARTICIPANTES_RC="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.chamadas().count("malote participantes"), 0)


for _nome in dir(base.RepetirDia):  # os testes herdados já rodam no módulo-base: aqui só os desta classe
    if _nome.startswith("test_") and _nome not in NomesERegrasUmaVez.__dict__:
        setattr(NomesERegrasUmaVez, _nome, None)
del base


if __name__ == "__main__":
    unittest.main()
