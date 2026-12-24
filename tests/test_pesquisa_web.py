"""`pesquisa_web`: o pedido deixa o modelo pesquisar na web, e só isso; desligada, o pedido é o de sempre."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from auxiliar import CFG, msg
from atento import configuracao as cf
from atento import plano as pl

PORTEIRO = os.path.join(os.path.dirname(__file__), "..", "exemplos", "porteiro-so-pesquisa.py")


def pedido(cfg):
    msgs = [msg(1, "a1", "persona, oi", 3)]
    return pl.montar_pedido(cfg, {"janela": msgs, "cands": [(msgs[0], "nome")]}, {}, "REGRAS", "CONTEXTO")


def bases(cfg):
    return pl.esquema_da_decisao(cfg)["properties"]["respostas"]["items"]["properties"]["base"]["enum"]


class PesquisaWeb(unittest.TestCase):
    def test_desligada_o_pedido_proibe_ferramenta_e_a_base_nao_tem_web(self):
        self.assertIn("Não use ferramentas, não leia arquivos e não envie nada", pedido(CFG))
        self.assertNotIn("pesquisa na web", pedido(CFG))
        self.assertEqual(bases(CFG), ["pasta", "conversa", "ambas"])

    def test_ligada_o_pedido_libera_so_a_pesquisa_e_a_base_aceita_web(self):
        cfg = {**CFG, "pesquisa_web": True}
        p = pedido(cfg)
        self.assertNotIn("Não use ferramentas, não leia arquivos", p)
        for trecho in ("pesquisa na web", "Não use nenhuma outra ferramenta", "não leia arquivos", "não grave nada",
                       "quem envia é o sistema", "não coloque nomes de pessoas"):
            self.assertIn(trecho, p)
        self.assertEqual(bases(cfg), ["pasta", "conversa", "ambas", "web"])

    def test_a_chave_nasce_desligada_e_so_aceita_booleano(self):
        self.assertIs(cf.PADROES["pesquisa_web"], False)
        exemplo = os.path.join(os.path.dirname(__file__), "..", "exemplos", "grupo.toml")
        with open(exemplo) as f:
            texto = f.read()
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "g.toml")
            for valor, ok in (("true", True), ('"false"', False), ("1", False)):
                with open(caminho, "w") as f:
                    f.write(f"pesquisa_web = {valor}\n" + texto)
                if ok:
                    self.assertIs(cf.carregar_configuracao(caminho)["pesquisa_web"], True)
                else:
                    with self.assertRaisesRegex(cf.ErroAtento, "pesquisa_web"):
                        cf.carregar_configuracao(caminho)


class Porteiro(unittest.TestCase):
    """O hook de exemplo: a garantia de que a pesquisa é a única ferramenta é do cliente do agente, não do pedido."""

    def decisao(self, entrada):
        r = subprocess.run([sys.executable, "-I", PORTEIRO], input=entrada, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]

    def test_so_a_pesquisa_passa(self):
        for nome in ("WebSearch", "ToolSearch", "StructuredOutput"):
            self.assertEqual(self.decisao(json.dumps({"tool_name": nome})), "allow", nome)
        for nome in ("Read", "Write", "Edit", "Bash", "WebFetch", "CronCreate", "mcp__x__y", "Agent", ""):
            self.assertEqual(self.decisao(json.dumps({"tool_name": nome})), "deny", nome)

    def test_entrada_ilegivel_e_negada(self):
        for entrada in ("", "não é json", "[1]", "null"):
            self.assertEqual(self.decisao(entrada), "deny", repr(entrada))


if __name__ == "__main__":
    unittest.main()
