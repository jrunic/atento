"""A documentação do produto acompanha o código: chaves de configuração, Parada de Emergência e glossário."""
import hashlib
import os
import re
import unicodedata
import unittest

from atento import configuracao as cf

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def le(*partes):
    with open(os.path.join(RAIZ, *partes)) as f:
        return f.read()


def documentos():
    """Todo o texto público do repositório: guias, referências, explicações, domínio, exemplos e glossário."""
    achados = []
    for raiz, _, nomes in os.walk(os.path.join(RAIZ, "docs")):
        achados += [os.path.join(raiz, n) for n in nomes if n.endswith(".md")]
    achados += [os.path.join(RAIZ, "exemplos", n) for n in os.listdir(os.path.join(RAIZ, "exemplos"))
                if n.endswith((".md", ".toml", ".py", ".txt"))]
    achados.append(os.path.join(RAIZ, "GLOSSARIO.md"))
    achados = [a for a in sorted(achados) if os.path.isfile(a)]
    return [(os.path.relpath(a, RAIZ), open(a, encoding="utf-8").read()) for a in achados]


def sem_frontmatter(texto):
    return re.sub(r"\A---\n.*?\n---\n", "", texto, flags=re.S)


def linhas_de_prosa(texto):
    """Cada linha de prosa, ou None onde há linha vazia, bloco de comando, tabela ou título."""
    saida, em_bloco = [], False
    for linha in sem_frontmatter(texto).splitlines():
        if linha.startswith("```"):
            em_bloco = not em_bloco
            saida.append(None)
        elif em_bloco or not linha.strip() or linha.startswith(("|", "#")):
            saida.append(None)
        else:
            saida.append(linha.strip())
    return saida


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

    def test_o_guia_de_servidor_exige_a_pasta_fora_de_git_e_a_parada_sem_sudo(self):
        guia = le("docs", "guias", "instalar-em-servidor.md")
        self.assertIn("rev-parse", guia)
        self.assertIn("fora de repositório git", guia)
        self.assertIn("Parada de Emergência", guia)
        secao = guia.split("## Parar")[1].split("\n## ")[0]
        comandos = "".join(bloco for i, bloco in enumerate(secao.split("```")) if i % 2 == 1)
        self.assertNotIn("sudo", comandos)

    def test_a_referencia_do_servidor_diz_o_que_o_atento_nao_isola(self):
        ref = le("docs", "referencias", "ambiente-de-um-servidor.md")
        for termo in ("ferramentas", "contexto que o provider injeta", "memória do cliente do modelo", "prazo_total_s"):
            self.assertIn(termo, ref)

    def test_nada_do_servidor_real_vai_para_a_documentacao(self):
        # os nomes proibidos ficam como hash: o teste de um repositório público não pode listá-los. Só cobrem três
        # nomes; o resto da lista é da varredura do repositório (scripts/varredura.py), que não roda no CI.
        proibidas = {"99528fd3576f987cfa8eaebdb5242ac0d30906b93fa5f53cb6e28faac0260121", "47612b3175fece07f6c3e91992412c5b16ca88a9068cb72fecbcf653eb5ffcd7", "04263f612337d1aacfcfa14881c7e2be0d7f5e4958a1bd4c08d5de2fd95321f9"}
        for caminho, texto in documentos():
            corpo = sem_frontmatter(texto)
            sem_acento = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
            achadas = [p for p in re.findall(r"[a-z0-9]+", sem_acento)
                       if hashlib.sha256(p.encode()).hexdigest() in proibidas]
            self.assertEqual(achadas, [], caminho)
            ips = [i for i in re.findall(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", texto)
                   if not i.startswith(("127.", "0."))]  # endereço de loopback não é de servidor nenhum
            self.assertEqual(ips, [], caminho)
            self.assertNotIn("castor.json", texto, caminho)
            sem_id = re.sub(r"(?m)^id: \d+$", "", texto)  # o `id` do frontmatter tem 12 dígitos e não é telefone
            telefones = (re.findall(r"(?<!\d)\d{10,}(?!\d)", sem_id)  # número corrido, de qualquer tamanho
                         + re.findall(r"(?<!\d)\+?\d{2}[ .-]?\(?\d{2}\)?[ .-]?9?\d{4}[ .-]?\d{4}(?!\d)", sem_id))
            reais = [n for n in telefones if "00000000" not in n and len(re.sub(r"\D", "", n)) >= 10]
            self.assertEqual(reais, [], f"{caminho}: número que não parece sintético")

    def test_todo_link_relativo_dos_documentos_resolve(self):
        for caminho, texto in documentos():
            for alvo in re.findall(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", sem_frontmatter(texto)):
                if alvo.startswith(("http://", "https://", "mailto:")):
                    continue
                arquivo, _, ancora = alvo.partition("#")
                destino = os.path.normpath(os.path.join(RAIZ, os.path.dirname(caminho), arquivo)) if arquivo \
                    else os.path.join(RAIZ, caminho)
                self.assertTrue(os.path.exists(destino), f"{caminho}: link quebrado para {alvo}")
                if ancora and destino.endswith(".md"):
                    with open(destino, encoding="utf-8") as f:
                        titulos = [re.sub(r"[^\w\- ]", "", t.lower()).strip().replace(" ", "-")
                                   for t in re.findall(r"(?m)^#{1,6} +(.+?)\s*$", sem_frontmatter(f.read()))]
                    self.assertIn(ancora, titulos, f"{caminho}: âncora inexistente em {alvo}")

    def test_nenhuma_prosa_de_tres_linhas_se_repete_entre_documentos(self):
        vistas = {}
        for caminho, texto in documentos():
            if not caminho.endswith(".md"):
                continue
            linhas = linhas_de_prosa(texto)
            for i in range(len(linhas) - 2):
                trio = tuple(linhas[i:i + 3])
                if None in trio:
                    continue
                outro = vistas.setdefault(trio, caminho)
                self.assertEqual(outro, caminho, f"{caminho} repete três linhas de {outro}: {trio[0][:60]}")
            for linha in linhas:  # o parágrafo escrito numa linha só: uma linha longa repetida vale por três
                if linha and len(linha) >= 200:
                    outro = vistas.setdefault(("longa", linha), caminho)
                    self.assertEqual(outro, caminho, f"{caminho} repete um parágrafo de {outro}: {linha[:60]}")

    def test_o_guia_diz_como_a_falha_aparece_e_o_wrapper_so_carrega_a_chave_pelo_nome(self):
        guia = le("docs", "guias", "instalar-em-servidor.md")
        for termo in ("como a falha aparece", "exatamente uma linha", "ausente", "vazia"):
            self.assertIn(termo, guia)
        self.assertNotIn('echo "$MALOTE', guia)

    def test_a_referencia_do_exemplo_cita_os_comandos_e_as_versoes_medidas(self):
        ref = le("docs", "referencias", "exemplo-grupo.md")
        for comando in ("listar", "criar", "sondar", "ligar", "parar", "religar"):
            self.assertIn(f"`{comando}", ref)
        for versao in ("0.20.0", "0.56.0"):
            self.assertIn(versao, ref)

    def test_o_glossario_separa_as_duas_travas(self):
        g = le("GLOSSARIO.md")
        self.assertIn("**Trava de execução**", g)
        self.assertIn("**Trava do modelo**", g)


if __name__ == "__main__":
    unittest.main()
