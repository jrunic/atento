"""Vários Grupos: Perfil de Disparo, chave desconhecida, nome, arquivo global e a lista de Grupos do diretório."""
import os
import tempfile
import unittest

from atento import configuracao as cf
from atento.erros import ErroAtento

RAIZ = os.path.join(os.path.dirname(__file__), "..")
EXEMPLO = os.path.join(RAIZ, "exemplos", "grupo.toml")


def texto_do_exemplo():
    with open(EXEMPLO) as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name

    def grupo(self, extra="", nome_arquivo="grupo.toml", troca=None):
        texto = texto_do_exemplo()
        for a, b in (troca or {}).items():
            self.assertIn(a, texto)
            texto = texto.replace(a, b)
        caminho = os.path.join(self.dir, nome_arquivo)
        with open(caminho, "w") as f:
            f.write(extra + "\n" + texto)
        return caminho


class PerfilDeDisparo(Base):
    def test_sem_a_chave_valem_os_quatro_gatilhos(self):
        cfg = cf.carregar_configuracao(self.grupo())
        self.assertEqual(cfg["gatilhos"], ["marcacao", "citacao", "nome", "continuacao"])

    def test_lista_escolhida_e_respeitada(self):
        cfg = cf.carregar_configuracao(self.grupo('gatilhos = ["marcacao", "nome"]'))
        self.assertEqual(cfg["gatilhos"], ["marcacao", "nome"])

    def test_lista_invalida_aborta(self):
        for valor in ("[]", '["marcacao", "marcacao"]', '["telepatia"]', '"marcacao"', "[1]", "true"):
            with self.subTest(valor=valor), self.assertRaises(ErroAtento) as ctx:
                cf.carregar_configuracao(self.grupo(f"gatilhos = {valor}"))
            self.assertIn("gatilhos", str(ctx.exception))

    def test_nome_regex_so_e_exigida_com_o_gatilho_nome(self):
        sem_regex = {"nome_regex = '\\bpersona\\b'": ""}
        cfg = cf.carregar_configuracao(self.grupo('gatilhos = ["marcacao"]', troca=sem_regex))
        self.assertNotIn("nome_regex", cfg)
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_configuracao(self.grupo('gatilhos = ["marcacao", "nome"]', troca=sem_regex))
        self.assertIn("nome_regex", str(ctx.exception))
        with self.assertRaises(ErroAtento):  # sem a chave `gatilhos` o Perfil é o dos quatro, que inclui o nome
            cf.carregar_configuracao(self.grupo(troca=sem_regex))

    def test_nome_regex_invalida_aborta_quando_o_nome_esta_ligado(self):
        invalida = {"nome_regex = '\\bpersona\\b'": "nome_regex = '(persona'"}
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_configuracao(self.grupo(troca=invalida))
        self.assertIn("nome_regex", str(ctx.exception))
        cf.carregar_configuracao(self.grupo('gatilhos = ["marcacao"]', troca=invalida))  # nome desligado: não se confere


class ChaveDesconhecida(Base):
    def test_chave_escrita_errada_aborta_dizendo_qual(self):
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_configuracao(self.grupo('gatilho = ["marcacao"]'))
        self.assertIn("gatilho", str(ctx.exception))
        self.assertIn("desconhecida", str(ctx.exception))

    def test_o_exemplo_do_repo_e_um_grupo_valido(self):
        self.assertEqual(cf.carregar_configuracao(EXEMPLO)["nome"], "grupo-exemplo")


class NomeDoGrupo(Base):
    def troca_nome(self, valor):
        return self.grupo(troca={'nome = "grupo-exemplo"': f"nome = {valor}"})

    def test_nomes_que_nao_servem_para_pasta_abortam(self):
        for valor in ('""', '"   "', '"a/b"', '"a\\\\b"', '".oculto"', '".."', '"PARAR"', '"parar"', "5", "true"):
            with self.subTest(valor=valor), self.assertRaises(ErroAtento):
                cf.carregar_configuracao(self.troca_nome(valor))

    def test_nome_comum_passa(self):
        self.assertEqual(cf.carregar_configuracao(self.troca_nome('"Grupo 2"'))["nome"], "Grupo 2")


class ArquivoGlobal(Base):
    def escreve(self, texto):
        with open(os.path.join(self.dir, "atento.toml"), "w") as f:
            f.write(texto)

    def test_sem_o_arquivo_o_teto_e_doze(self):
        self.assertEqual(cf.carregar_global(self.dir), {"max_respostas_hora_total": 12})

    def test_teto_configurado(self):
        self.escreve("max_respostas_hora_total = 3\n")
        self.assertEqual(cf.carregar_global(self.dir)["max_respostas_hora_total"], 3)

    def test_teto_invalido_aborta(self):
        for valor in ('"3"', "0", "-1", "true", "1.5"):
            self.escreve(f"max_respostas_hora_total = {valor}\n")
            with self.subTest(valor=valor), self.assertRaises(ErroAtento):
                cf.carregar_global(self.dir)

    def test_chave_desconhecida_aborta_e_um_grupo_nesse_arquivo_recebe_a_dica(self):
        self.escreve("max_resposta_hora_total = 3\n")
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_global(self.dir)
        self.assertIn("max_resposta_hora_total", str(ctx.exception))
        self.escreve(texto_do_exemplo())
        with self.assertRaises(ErroAtento) as ctx:
            cf.carregar_global(self.dir)
        self.assertIn("renomeado", str(ctx.exception))

    def test_arquivo_ilegivel_aborta(self):
        self.escreve("isto não é toml")
        with self.assertRaises(ErroAtento):
            cf.carregar_global(self.dir)

    def test_arquivo_global_que_nao_e_utf8_aborta_com_erro_do_atento(self):
        with open(os.path.join(self.dir, "atento.toml"), "wb") as f:
            f.write(b'max_respostas_hora_total = "caf\xe9"')
        with self.assertRaises(ErroAtento):
            cf.carregar_global(self.dir)


class ListaDeGrupos(Base):
    def test_ordem_alfabetica_e_o_arquivo_global_nao_e_grupo(self):
        self.grupo(nome_arquivo="b.toml")
        self.grupo(nome_arquivo="a.toml")
        with open(os.path.join(self.dir, "atento.toml"), "w") as f:
            f.write("max_respostas_hora_total = 3\n")
        entradas = cf.listar_grupos(self.dir)
        self.assertEqual([e["arquivo"] for e in entradas], ["a.toml", "b.toml"])
        self.assertTrue(all(e["erro"] is None and e["cfg"]["nome"] == "grupo-exemplo" for e in entradas))

    def test_erro_de_um_arquivo_e_so_daquele_grupo_e_guarda_o_que_se_sabe_dele(self):
        self.grupo(nome_arquivo="a.toml", extra='gatilho = ["nome"]')
        self.grupo(nome_arquivo="b.toml")
        with open(os.path.join(self.dir, "c.toml"), "w") as f:
            f.write("quebrado [[[")
        a, b, c = cf.listar_grupos(self.dir)
        self.assertIsNone(a["cfg"])
        self.assertIn("gatilho", str(a["erro"]))
        self.assertEqual(a["bruto"]["endereco"], "120000000000000001@g.us")
        self.assertIsNone(b["erro"])
        self.assertIsNone(c["cfg"])
        self.assertEqual(c["bruto"], {})

    def test_diretorio_sem_grupo_aborta(self):
        with self.assertRaises(ErroAtento):
            cf.listar_grupos(self.dir)

    def test_grupo_chamado_atento_toml_sozinho_recebe_a_dica_de_renomear(self):
        self.grupo(nome_arquivo="atento.toml")
        with self.assertRaises(ErroAtento) as ctx:
            cf.listar_grupos(self.dir)
        self.assertIn("renomeie", str(ctx.exception))

    def test_arquivo_que_nao_e_utf8_e_so_daquele_grupo(self):
        with open(os.path.join(self.dir, "a.toml"), "wb") as f:
            f.write(b'nome = "caf\xe9"')
        self.grupo(nome_arquivo="b.toml")
        a, b = cf.listar_grupos(self.dir)
        self.assertIn("UnicodeDecodeError", str(a["erro"]))
        self.assertIsNone(b["erro"])
