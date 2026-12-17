"""Conflitos entre Grupos: nome, endereço, conversa, workspace e pasta repetidos (ou uma pasta dentro da outra)."""
import os
import tempfile
import unittest

from atento.grupos import conflitos_entre_grupos


def grupo(arquivo, **campos):
    cfg = {"nome": arquivo, "endereco": f"{arquivo}@g.us", "conversa_id": f"c-{arquivo}",
           "workspace": f"w-{arquivo}", "pasta": f"/tmp/atento-teste-pastas/{arquivo}", **campos}
    return {"arquivo": f"{arquivo}.toml", "cfg": cfg, "bruto": cfg, "erro": None}


class Conflitos(unittest.TestCase):
    def test_grupos_distintos_nao_tem_conflito(self):
        self.assertEqual(conflitos_entre_grupos([grupo("a"), grupo("b"), grupo("c")]), [])

    def test_um_teste_por_campo_repetido(self):
        for campo, valor in (("nome", "igual"), ("endereco", "x@g.us"), ("conversa_id", "c1"), ("workspace", "w1"),
                             ("pasta", "/tmp/atento-teste-pastas/mesma")):
            with self.subTest(campo=campo):
                motivos = conflitos_entre_grupos([grupo("a", **{campo: valor}), grupo("b", **{campo: valor})])
                self.assertEqual(len(motivos), 1)
                self.assertIn(f"`{campo}`", motivos[0])
                self.assertIn("a.toml", motivos[0])
                self.assertIn("b.toml", motivos[0])

    def test_nome_nao_distingue_maiuscula(self):
        self.assertEqual(len(conflitos_entre_grupos([grupo("a", nome="Casa"), grupo("b", nome="casa")])), 1)

    def test_pasta_dentro_de_pasta_conta_nos_dois_sentidos(self):
        mae, filha = "/tmp/atento-teste-pastas/mae", "/tmp/atento-teste-pastas/mae/filha"
        for a, b in ((mae, filha), (filha, mae)):
            self.assertEqual(len(conflitos_entre_grupos([grupo("a", pasta=a), grupo("b", pasta=b)])), 1)

    def test_pasta_irma_com_prefixo_parecido_nao_conta(self):
        motivos = conflitos_entre_grupos([grupo("a", pasta="/tmp/atento-teste-pastas/casa"),
                                          grupo("b", pasta="/tmp/atento-teste-pastas/casa2")])
        self.assertEqual(motivos, [])

    def test_pasta_e_comparada_pelo_caminho_real(self):
        with tempfile.TemporaryDirectory() as d:
            real = os.path.join(d, "real")
            os.makedirs(real)
            atalho = os.path.join(d, "atalho")
            os.symlink(real, atalho)
            self.assertEqual(len(conflitos_entre_grupos([grupo("a", pasta=real), grupo("b", pasta=atalho)])), 1)

    def test_grupo_com_erro_entra_na_conferencia_com_o_que_se_sabe_dele(self):
        quebrado = {"arquivo": "b.toml", "cfg": None, "erro": "defeito",
                    "bruto": {"endereco": "a@g.us", "pasta": "/tmp/atento-teste-pastas/b"}}
        motivos = conflitos_entre_grupos([grupo("a"), quebrado])
        self.assertEqual(len(motivos), 1)
        self.assertIn("`endereco`", motivos[0])

    def test_grupo_sem_nada_conhecido_nao_quebra_a_conferencia(self):
        vazio = {"arquivo": "c.toml", "cfg": None, "bruto": {}, "erro": "ilegível"}
        self.assertEqual(conflitos_entre_grupos([grupo("a"), vazio]), [])
