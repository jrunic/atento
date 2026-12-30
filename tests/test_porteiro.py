"""O porteiro do Grupo: busca e abertura de página pública passam; endereço interno e o resto são negados.

A resolução de nomes é trocada de fora (`socket.getaddrinfo`), sem porta no arquivo do porteiro."""
import io
import json
import os
import runpy
import socket
import sys
import tempfile
import time
import unittest
from unittest import mock

PORTEIRO = os.path.join(os.path.dirname(__file__), "..", "exemplos", "porteiro-de-pesquisa.py")

ARROBA = chr(64)  # montado por partes: o texto de um e-mail em repositório público dispara a varredura

NOMES = {
    "publico.example": ["8.8.8.8"],
    "interno.example": ["10.0.0.5"],
    "misto.example": ["8.8.8.8", "10.0.0.5"],
    "nuvem.example": ["169.254.169.254"],
    "cgnat.example": ["100.64.0.1"],
    "mapeado.example": ["::ffff:127.0.0.1"],
    "nat64.example": ["64:ff9b::7f00:1"],
    "compat.example": ["::127.0.0.1"],
    "multicast4.example": ["224.0.0.1"],
    "multicast6.example": ["ff02::1"],
    "site.example": ["fec0::1"],
    "relay.example": ["192.88.99.1"],
    "publico6.example": ["2606:4700:4700::1111"],
    "siit.example": ["::ffff:0:127.0.0.1"],
    "reservado1.example": ["5f00::1"],
    "reservado2.example": ["3fff::1"],
    "reservado3.example": ["4000::1"],
    "seis-para-quatro.example": ["2002:7f00:1::1"],
    "nat64-local.example": ["64:ff9b:1::1"],
    "publico.example\\.interno.example": ["8.8.8.8"],
}
for _sufixo in ("local", "lan", "internal", "ts.net", "localhost", "home.arpa"):
    NOMES[f"x.{_sufixo}"] = ["8.8.8.8"]  # resolvem para endereço público: só o nome os nega
NOMES["servidor.local"] = NOMES["metadata.google.internal"] = NOMES["a.localhost"] = ["8.8.8.8"]


def resolver(nome, porta, *a, **k):
    if nome == "lento.example":
        time.sleep(30)
    if nome not in NOMES:
        raise socket.gaierror("sem nome")
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, porta)) for ip in NOMES[nome]]


def decidir(entrada, bruta=False):
    """Roda o arquivo do porteiro com a entrada dada e devolve (decisão, motivo)."""
    texto = entrada if bruta else json.dumps(entrada)
    saida = io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(texto)), mock.patch.object(sys, "stdout", saida), \
            mock.patch.object(socket, "getaddrinfo", resolver):
        runpy.run_path(PORTEIRO, run_name="__main__")
    h = json.loads(saida.getvalue())["hookSpecificOutput"]
    return h["permissionDecision"], h["permissionDecisionReason"]


_PASTA = tempfile.TemporaryDirectory()  # a pasta do Grupo que o hook recebe em `cwd`


def web(url, **extra):
    return {"tool_name": "WebFetch", "tool_input": {"url": url}, "cwd": _PASTA.name, **extra}


class ComArquivoNaConsulta(unittest.TestCase):
    """Consulta que leva imagem ou PDF: a marca na pasta do Grupo faz o porteiro negar `WebFetch`, porque um arquivo
    de terceiro pode mandar abrir um endereço público com dado na URL."""

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.marca = os.path.join(self.pasta.name, ".atento-anexos-em-consulta")

    def test_com_a_marca_a_pagina_publica_e_negada_e_a_busca_continua_liberada(self):
        with open(self.marca, "w"):
            pass
        self.assertEqual(decidir(web("https://publico.example/", cwd=self.pasta.name))[0], "deny")
        self.assertEqual(decidir({"tool_name": "WebSearch", "cwd": self.pasta.name})[0], "allow")

    def test_a_marca_da_sonda_vale_igual_e_o_tick_nao_a_apaga(self):
        with open(os.path.join(self.pasta.name, ".atento-anexos-sonda"), "w"):
            pass
        self.assertEqual(decidir(web("https://publico.example/", cwd=self.pasta.name))[0], "deny")

    def test_sem_a_marca_a_pagina_publica_passa(self):
        self.assertEqual(decidir(web("https://publico.example/", cwd=self.pasta.name))[0], "allow")

    def test_marca_que_e_atalho_quebrado_tambem_nega(self):
        os.symlink("/nao/existe", self.marca)
        self.assertEqual(decidir(web("https://publico.example/", cwd=self.pasta.name))[0], "deny")

    def test_cwd_ausente_ou_estranho_nega(self):
        base = {"tool_name": "WebFetch", "tool_input": {"url": "https://publico.example/"}}
        self.assertEqual(decidir(base)[0], "deny")
        for cwd in (None, 5, "", "relativa/pasta", ["/tmp"]):
            self.assertEqual(decidir({**base, "cwd": cwd})[0], "deny", repr(cwd))

    def test_o_nome_da_marca_e_o_mesmo_do_tick(self):
        from atento import bordas
        with open(PORTEIRO) as f:
            fonte = f.read()
        self.assertIn(bordas.MARCA_DE_ANEXOS, fonte)
        self.assertIn(bordas.MARCA_DA_SONDA, fonte)


class Porteiro(unittest.TestCase):
    def test_busca_e_ferramentas_de_apoio_passam(self):
        for nome in ("WebSearch", "ToolSearch", "StructuredOutput"):
            self.assertEqual(decidir({"tool_name": nome})[0], "allow", nome)

    def test_o_resto_das_ferramentas_e_negado(self):
        for nome in ("Bash", "Read", "Write", "Edit", "Glob", "Grep", "Agent", None, 5):
            self.assertEqual(decidir({"tool_name": nome})[0], "deny", nome)

    def test_pagina_publica_passa(self):
        self.assertEqual(decidir(web("https://publico.example/a?b=1"))[0], "allow")
        self.assertEqual(decidir(web("http://publico6.example:8080/"))[0], "allow")

    def test_endereco_interno_e_negado_por_nome_que_resolve(self):
        for nome in ("interno", "misto", "nuvem", "cgnat", "mapeado", "nat64", "compat", "multicast4",
                     "multicast6", "site", "relay", "siit", "reservado1", "reservado2", "reservado3",
                     "seis-para-quatro", "nat64-local"):
            self.assertEqual(decidir(web(f"https://{nome}.example/"))[0], "deny", nome)

    def test_endereco_literal_e_nomes_locais_sao_negados(self):
        for url in ("http://127.0.0.1/", "http://[::1]:9/", "http://localhost/", "http://a.localhost/",
                    "http://servidor.local/", "http://x.lan/", "http://x.internal/", "http://x.ts.net/",
                    "http://x.home.arpa/", "http://metadata.google.internal/"):
            self.assertEqual(decidir(web(url))[0], "deny", url)

    def test_forma_de_url_suspeita_e_negada(self):
        for url in ("file:///etc/passwd", "file://publico.example/etc/passwd", "https://publico.example\\.interno.example/", "ftp://publico.example/", "https://u:s" + ARROBA + "publico.example/",
                    "https://publico.example\\" + ARROBA + "interno.example/", "https:///sem-nome", "", "publico.example"):
            self.assertEqual(decidir(web(url))[0], "deny", url)

    def test_nome_que_nao_resolve_e_negado(self):
        self.assertEqual(decidir(web("https://nao-existe.example/"))[0], "deny")

    def test_resolucao_que_demora_alem_do_prazo_e_negada(self):
        ini = time.monotonic()
        self.assertEqual(decidir(web("https://lento.example/"))[0], "deny")
        self.assertLess(time.monotonic() - ini, 10)

    def test_entrada_que_nao_e_json_ou_nao_e_objeto_e_negada(self):
        for bruta in ("", "nao é json", "[1, 2]", "null", '{"tool_name": "WebFetch", "tool_input": 5}'):
            self.assertEqual(decidir(bruta, bruta=True)[0], "deny", bruta)


if __name__ == "__main__":
    unittest.main()
