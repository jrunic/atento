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

    def test_os_exemplos_formam_um_diretorio_de_configuracao_valido_com_dois_grupos(self):
        from atento.grupos import conflitos_entre_grupos
        diretorio = os.path.join(RAIZ, "exemplos")
        entradas = cf.listar_grupos(diretorio)
        self.assertEqual([e["erro"] for e in entradas], [None, None])
        self.assertEqual([e["cfg"]["nome"] for e in entradas], ["grupo-exemplo", "segundo-grupo"])
        self.assertEqual(conflitos_entre_grupos(entradas), [])
        self.assertEqual(cf.carregar_global(diretorio)["max_respostas_hora_total"], 12)

    def test_a_referencia_documenta_o_arquivo_global_e_o_glossario_o_limite_total(self):
        referencia = le("docs", "referencias", "configuracao-de-um-grupo.md")
        for trecho in ("atento.toml", "max_respostas_hora_total", "Conflitos entre Grupos", "limite total"):
            self.assertIn(trecho, referencia)
        self.assertIn("max_respostas_hora_total", le("GLOSSARIO.md"))

    def test_a_dependencia_da_listagem_de_workspaces_do_paseo_esta_declarada_com_a_versao(self):
        referencia, contexto = le("docs", "referencias", "configuracao-de-um-grupo.md"), le("CONTEXTO.md")
        for texto in (referencia, contexto):
            self.assertIn("paseo workspace ls --background --json" if texto is referencia else "workspace ls --background --json", texto)
            self.assertIn("0.19.3", texto)

    def test_o_guia_da_parada_diz_a_diferenca_entre_a_global_e_a_de_um_grupo(self):
        self.assertIn("parado=emergencia grupo=<nome>", le("docs", "guias", "parar-o-atento.md"))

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

    def test_toda_opcao_do_repetir_dia_esta_na_referencia(self):
        import argparse
        from atento import cli
        referencia = le("docs", "referencias", "comando-repetir-dia.md")
        sub = next(x for x in cli.construir_parser()._actions if isinstance(x, argparse._SubParsersAction))
        opcoes = {o for acao in sub.choices["repetir-dia"]._actions for o in acao.option_strings
                  if o.startswith("--") and o != "--help"}
        self.assertEqual(opcoes, {"--dia", "--alternativa", "--sem-modelo", "--fuso", "--passo", "--json"})
        self.assertEqual(sorted(o for o in opcoes if f"`{o}" not in referencia), [])

    def test_a_alternativa_documentada_e_a_que_o_codigo_aceita(self):
        from atento.alternativa import MUDAM
        referencia = le("docs", "referencias", "comando-repetir-dia.md")
        self.assertEqual(sorted(c for c in MUDAM if f"`{c}`" not in referencia), [])

    def test_o_guia_da_repeticao_declara_o_que_ela_nao_reproduz_e_o_que_nao_grava(self):
        guia = le("docs", "guias", "repetir-um-dia.md")
        for trecho in ("Não envia e não grava nada", "O texto vale o de hoje", "Os Limites não cortam",
                       "Consulta que falha não é repetida", "A ordem é a de ocorrência", "atento-repeticao"):
            self.assertIn(trecho, guia)

    def test_o_glossario_e_o_dominio_tem_a_repeticao(self):
        glossario, dominio = le("GLOSSARIO.md"), le("docs", "dominio", "vigilancia-de-grupo.md")
        for termo in ("Repetição de dia", "Dia de referência", "Fala de então"):
            self.assertIn(f"**{termo}**", glossario)
            self.assertIn(termo, dominio)
        self.assertNotIn("Resposta histórica", glossario + dominio)

    def test_o_contexto_diz_que_o_envio_liga_so_pela_chave(self):
        self.assertIn("`enviar`", le("CONTEXTO.md"))


if __name__ == "__main__":
    unittest.main()
