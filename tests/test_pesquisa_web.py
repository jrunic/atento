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

PORTEIRO = os.path.join(os.path.dirname(__file__), "..", "exemplos", "porteiro-de-pesquisa.py")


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
        for trecho in ("pesquisar na web", "abrir páginas públicas", "não leia arquivos", "não grave nada",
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


FRASE_ANTIGA = ("Quando o contexto da pasta não bastar, você pode usar a pesquisa na web. Não use nenhuma outra "
                "ferramenta, não leia arquivos, não grave nada e não envie nada; quem envia é o sistema. Na "
                "pesquisa, não coloque nomes de pessoas, telefones nem outros dados do grupo.")
FRASE_NOVA = ("Quando o contexto da pasta não bastar, você pode pesquisar na web e abrir páginas públicas, e só "
              "isso: não leia arquivos, não grave nada e não envie nada; quem envia é o sistema. Na pesquisa e "
              "nos endereços que abrir, não coloque nomes de pessoas, telefones nem outros dados do grupo.")


def pedido_inteiro(web, enc):
    cfg = {**CFG, "pesquisa_web": web, "marcar_encaminhamento": enc}
    msgs = [msg(1, "a1", "persona, oi", 3), msg(2, "a2", "tudo bem?", 2)]
    return pl.montar_pedido(cfg, {"janela": msgs, "cands": [(msgs[0], "nome")]}, {}, "REGRAS", "CONTEXTO")


class PedidoCongelado(unittest.TestCase):
    """O pedido de `d89a120` (v0.1.4) é o ponto de comparação: só a frase da pesquisa muda."""

    def setUp(self):
        with open(os.path.join(os.path.dirname(__file__), "fixtures", "pedidos-v0.1.4.json"), encoding="utf-8") as f:
            self.v014 = json.load(f)

    def test_com_a_pesquisa_desligada_o_pedido_e_identico_ao_da_v014(self):
        for enc in (False, True):
            self.assertEqual(pedido_inteiro(False, enc), self.v014[f"web=False,enc={enc}"])

    def test_com_a_pesquisa_ligada_so_a_frase_muda(self):
        for enc in (False, True):
            antigo = self.v014[f"web=True,enc={enc}"]
            self.assertIn(FRASE_ANTIGA, antigo)
            self.assertEqual(pedido_inteiro(True, enc), antigo.replace(FRASE_ANTIGA, FRASE_NOVA))

    def test_a_frase_nova_oferece_a_pagina_publica_e_nao_a_frase_antiga(self):
        p = pedido_inteiro(True, False)
        self.assertIn("abrir páginas públicas", p)
        self.assertNotIn("Não use nenhuma outra ferramenta", p)
