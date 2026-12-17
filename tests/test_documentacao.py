"""A documentação do produto acompanha o código: chaves de configuração, Parada de Emergência e glossário."""
import os
import unittest

from atento import configuracao as cf

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def le(*partes):
    with open(os.path.join(RAIZ, *partes)) as f:
        return f.read()


class Documentacao(unittest.TestCase):
    def test_toda_chave_de_configuracao_esta_na_referencia(self):
        referencia = le("docs", "referencias", "configuracao-de-um-grupo.md")
        chaves = set(cf.OBRIGATORIOS) | set(cf.PADROES) | {"configuracao_envio"}
        faltam = sorted(c for c in chaves if f"`{c}`" not in referencia and c != "ambiente")
        self.assertEqual(faltam, [])

    def test_o_exemplo_mostra_as_chaves_do_envio_desligadas(self):
        exemplo = le("exemplos", "grupo.toml")
        for chave in ("enviar", "configuracao_envio", "max_respostas_hora"):
            self.assertIn(chave, exemplo)
        self.assertNotIn("\nenviar = true", exemplo)

    def test_o_guia_da_parada_diz_como_parar_religar_e_o_que_ela_nao_alcanca(self):
        guia = le("docs", "guias", "parar-o-atento.md")
        for trecho in ("PARAR", "parado=emergencia", "Religar", "não alcança"):
            self.assertIn(trecho, guia)

    def test_o_guia_do_dry_run_nao_diz_mais_que_a_versao_nao_envia(self):
        self.assertNotIn("Esta versão não envia", le("docs", "guias", "primeiro-tick-em-dry-run.md"))

    def test_o_glossario_tem_os_termos_novos(self):
        glossario = le("GLOSSARIO.md")
        for termo in ("Resposta decidida", "Menção desconhecida", "Parada de Emergência"):
            self.assertIn(f"**{termo}**", glossario)

    def test_o_contexto_diz_que_o_envio_liga_so_pela_chave(self):
        self.assertIn("`enviar`", le("CONTEXTO.md"))


if __name__ == "__main__":
    unittest.main()
