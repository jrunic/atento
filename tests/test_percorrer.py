"""Percorrer os Grupos: falha isolada, conflito, Parada global e de um Grupo, Limite Total no código de saída."""
import json
import os
import tempfile
import unittest

from atento.erros import ErroAtento
from atento.grupos import conferir_workspace, percorrer

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def relato(**extra):
    base = {"novas": 0, "candidatas": 0, "descartadas": [], "respostas": 0, "recusadas": 0, "silencios": 0,
            "omitidas": 0, "expiradas": 0, "semeadas": 0, "reiniciou": False, "parado": False, "retomada": 0,
            "enviadas": 0, "pendentes": 0, "falharam": 0, "limite": 0, "limite_total": 0,
            "edicoes_ignoradas": 0, "mencoes_desconhecidas": 0}
    return {**base, **extra}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        with open(os.path.join(RAIZ, "exemplos", "grupo.toml")) as f:
            self.modelo = f.read()
        self.chamados, self.tetos = [], []
        self.global_parada = False

    def grupo(self, arquivo, nome=None, **troca):
        nome = nome or arquivo
        texto = self.modelo
        pares = {'nome = "grupo-exemplo"': f'nome = "{nome}"',
                 'endereco = "120000000000000001@g.us"': f'endereco = "{nome}@g.us"',
                 'conversa_id = "conversa-1"': f'conversa_id = "c-{nome}"',
                 'workspace = "workspace-exemplo"': f'workspace = "w-{nome}"',
                 'pasta = "/caminho/para/a/pasta-do-grupo"': f'pasta = "/tmp/atento-teste-pastas/{nome}"', **troca}
        for a, b in pares.items():
            self.assertIn(a, texto)
            texto = texto.replace(a, b)
        with open(os.path.join(self.dir, arquivo + ".toml"), "w") as f:
            f.write(texto)

    def roda(self, respostas=None, parada=lambda: False):
        respostas = respostas or {}

        def rodar(cfg, teto):
            self.chamados.append(cfg["nome"])
            self.tetos.append(teto)
            r = respostas.get(cfg["nome"], relato())
            if isinstance(r, Exception):
                raise r
            return r
        return percorrer(self.dir, rodar, lambda: self.global_parada or parada())


class FalhaIsolada(Base):
    def test_dois_grupos_rodam_na_ordem_do_arquivo_e_cada_linha_leva_o_nome(self):
        self.grupo("b")
        self.grupo("a")
        codigo, saida, erro = self.roda({"a": relato(candidatas=1), "b": relato(enviadas=1)})
        self.assertEqual((codigo, self.chamados, erro), (0, ["a", "b"], []))
        self.assertEqual([json.loads(l)["grupo"] for l in saida], ["a", "b"])

    def test_tick_ocioso_nao_escreve_nada(self):
        self.grupo("a")
        self.assertEqual(self.roda(), (0, [], []))

    def test_erro_de_um_grupo_nao_impede_o_outro_e_sai_1_dizendo_qual(self):
        self.grupo("a")
        self.grupo("b")
        codigo, saida, erro = self.roda({"a": ErroAtento("malote saiu 1"), "b": relato(enviadas=1)})
        self.assertEqual((codigo, self.chamados), (1, ["a", "b"]))
        self.assertEqual(erro, ["atento: grupo a: malote saiu 1"])
        self.assertEqual(json.loads(saida[0])["grupo"], "b")

    def test_excecao_imprevista_e_so_do_grupo_e_so_o_tipo_aparece(self):
        self.grupo("a")
        self.grupo("b")
        codigo, saida, erro = self.roda({"a": KeyError("texto secreto da mensagem"), "b": relato(enviadas=1)})
        self.assertEqual((codigo, self.chamados), (1, ["a", "b"]))
        self.assertEqual(erro, ["atento: grupo a: erro inesperado (KeyError)"])
        self.assertNotIn("secreto", str(erro) + str(saida))

    def test_arquivo_de_configuracao_com_defeito_e_so_daquele_grupo(self):
        self.grupo("b")
        with open(os.path.join(self.dir, "a.toml"), "w") as f:
            f.write("quebrado [[[")
        codigo, saida, erro = self.roda({"b": relato(enviadas=1)})
        self.assertEqual((codigo, self.chamados), (1, ["b"]))
        self.assertEqual(len(erro), 1)
        self.assertIn("a.toml", erro[0])

    def test_o_teto_total_do_arquivo_global_chega_a_cada_grupo(self):
        self.grupo("a")
        with open(os.path.join(self.dir, "atento.toml"), "w") as f:
            f.write("max_respostas_hora_total = 4\n")
        self.roda()
        self.assertEqual(self.tetos, [4])


class ConflitoEArquivoGlobal(Base):
    def test_conflito_aborta_tudo_antes_de_rodar_qualquer_grupo(self):
        self.grupo("a")
        self.grupo("b")
        self.grupo("c")
        # b com o mesmo endereço de a
        with open(os.path.join(self.dir, "b.toml")) as f:
            texto = f.read().replace('endereco = "b@g.us"', 'endereco = "a@g.us"')
        with open(os.path.join(self.dir, "b.toml"), "w") as f:
            f.write(texto)
        codigo, saida, erro = self.roda()
        self.assertEqual((codigo, self.chamados, saida), (1, [], []))
        self.assertIn("conflito entre Grupos", erro[0])
        self.assertIn("`endereco`", erro[0])

    def test_arquivo_global_com_erro_aborta_tudo(self):
        self.grupo("a")
        with open(os.path.join(self.dir, "atento.toml"), "w") as f:
            f.write("max_resposta_hora_total = 4\n")
        codigo, saida, erro = self.roda()
        self.assertEqual((codigo, self.chamados), (1, []))
        self.assertIn("atento.toml", erro[0])

    def test_diretorio_sem_grupo_e_erro(self):
        self.assertEqual(self.roda()[0], 1)


class Parada(Base):
    def test_parada_global_roda_cada_grupo_que_abre_para_marcar_e_imprime_uma_linha_so(self):
        self.grupo("a")
        self.grupo("b")
        self.global_parada = True
        codigo, saida, erro = self.roda({"a": relato(parado=True), "b": relato(parado=True)})
        self.assertEqual((codigo, saida, erro, self.chamados), (0, ["parado=emergencia"], [], ["a", "b"]))

    def test_parada_global_vence_conflito_arquivo_com_erro_e_arquivo_global_ruim(self):
        self.grupo("a")
        self.grupo("b", nome="a")  # mesmo nome: conflito
        with open(os.path.join(self.dir, "c.toml"), "w") as f:
            f.write("quebrado [[[")
        with open(os.path.join(self.dir, "atento.toml"), "w") as f:
            f.write("x = 1\n")
        self.global_parada = True
        self.assertEqual(self.roda()[:1], (0,))
        self.assertEqual(self.roda()[1], ["parado=emergencia"])

    def test_parada_global_vence_so_o_conflito(self):
        self.grupo("a")
        self.grupo("b", nome="a")  # mesmo nome: conflito, e nada mais de errado no diretório
        self.global_parada = True
        codigo, saida, erro = self.roda({"a": relato(parado=True)})
        self.assertEqual((codigo, saida, erro), (0, ["parado=emergencia"], []))
        self.assertEqual(self.chamados, ["a", "a"])  # cada Grupo que abre roda para ficar marcado
        self.global_parada = False
        self.assertEqual(self.roda()[0], 1)  # sem a Parada, o mesmo diretório é recusado

    def test_parada_global_com_diretorio_ilegivel_sai_0(self):
        self.global_parada = True
        self.assertEqual(self.roda(), (0, ["parado=emergencia"], []))

    def test_parada_de_um_grupo_so_para_aquele_e_o_outro_responde(self):
        self.grupo("a")
        self.grupo("b")
        codigo, saida, erro = self.roda({"a": relato(parado=True), "b": relato(enviadas=1)})
        self.assertEqual((codigo, erro), (0, []))
        self.assertEqual(saida[0], "parado=emergencia grupo=a")
        self.assertEqual(json.loads(saida[1])["grupo"], "b")

    def test_parada_global_que_aparece_no_meio_vale_para_os_grupos_seguintes(self):
        self.grupo("a")
        self.grupo("b")
        estado = {"a_rodou": False}

        def parada():
            return estado["a_rodou"]

        def rodar(cfg, teto):
            self.chamados.append(cfg["nome"])
            if cfg["nome"] == "a":
                estado["a_rodou"] = True
                return relato(enviadas=1)
            return relato(parado=True)
        codigo, saida, erro = percorrer(self.dir, rodar, parada)
        self.assertEqual((codigo, self.chamados), (0, ["a", "b"]))
        self.assertEqual(json.loads(saida[0])["grupo"], "a")
        self.assertEqual(saida[1:], ["parado=emergencia"])


class LimiteTotalNoCodigoDeSaida(Base):
    def test_descarte_pelo_limite_total_sai_1_com_uma_linha_por_grupo_sem_texto(self):
        self.grupo("a")
        self.grupo("b")
        codigo, saida, erro = self.roda({"a": relato(limite_total=2), "b": relato(enviadas=1)})
        self.assertEqual(codigo, 1)
        self.assertEqual(len(erro), 1)
        self.assertIn("grupo a", erro[0])
        self.assertIn("Limite Total", erro[0])
        self.assertEqual(len(saida), 2)  # o descarte também é atividade: a linha de contagens sai

    def test_descarte_pelo_limite_total_antes_da_parada_do_meio_do_tick_ainda_sai_1(self):
        self.grupo("a")
        codigo, saida, erro = self.roda({"a": relato(parado=True, limite_total=1)})
        self.assertEqual(codigo, 1)
        self.assertIn("Limite Total", erro[0])
        self.assertEqual(saida, ["parado=emergencia grupo=a"])

    def test_tick_seguinte_sem_descarte_sai_0(self):
        self.grupo("a")
        self.assertEqual(self.roda({"a": relato(limite_total=0)}), (0, [], []))


class ConferenciaDoWorkspace(unittest.TestCase):
    CFG = {"workspace": "w1", "pasta": "/tmp/atento-teste-pastas/a"}

    def test_passa_quando_o_diretorio_e_a_pasta(self):
        conferir_workspace(self.CFG, {"w1": "/tmp/atento-teste-pastas/a"})

    def test_workspace_inexistente_e_de_outro_diretorio_falham_sem_texto_do_grupo(self):
        for mapa in ({}, {"w2": "/tmp/atento-teste-pastas/a"}, {"w1": "/tmp/atento-teste-pastas/outra"}):
            with self.subTest(mapa=mapa), self.assertRaises(ErroAtento) as ctx:
                conferir_workspace(self.CFG, mapa)
            self.assertIn("w1", str(ctx.exception))

    def test_compara_pelo_caminho_real(self):
        with tempfile.TemporaryDirectory() as d:
            real = os.path.join(d, "real")
            os.makedirs(real)
            atalho = os.path.join(d, "atalho")
            os.symlink(real, atalho)
            conferir_workspace({"workspace": "w1", "pasta": atalho}, {"w1": real})
