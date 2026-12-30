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


GUIAS_NOVOS = ("personalizar-o-atento.md", "mudar-regras-e-contexto-de-um-grupo.md", "acrescentar-um-grupo.md",
               "criar-gatilho-ou-perfil-novo.md", "agendar-o-tick.md", "ligar-anexos-em-um-grupo.md")

# o que cada guia precisa dizer (a distribuição dos itens do critério 2 da spec do ciclo 6)
OBRIGATORIOS_POR_GUIA = {
    "personalizar-o-atento.md": ["O que o Atento não isola", "O que quem administra a instalação faz sozinha",
                                 "O que pede quem mantém o código", "Parada de Emergência"],
    "mudar-regras-e-contexto-de-um-grupo.md": ["Limite Total", "aborta o Grupo", "com e sem acento", "`[ambiente]`",
                                               "repetir-um-dia.md#medir-um-perfil-novo", "não reproduz", "aspas simples", "nunca vira `true` à mão"],
    "acrescentar-um-grupo.md": ["fora de repositório git", "nunca é a de um projeto real", "persona_tokens",
                                "--background", "sonda", "não se delega a um agente", "Parada de Emergência", "dono do Grupo",
                                "mencao_desconhecida", "Refazer o teto e o intervalo"],
    "criar-gatilho-ou-perfil-novo.md": ["lista padrão", "conta no GitHub", "fora do Atento", "repetir-dia",
                                        "tipo_de_provocacao", "MUDAM", "PADROES", "para fora do diretório de configuração", "remote add",
                                        "logo antes"],
    "ligar-anexos-em-um-grupo.md": ["dono do Grupo", "histórico do cliente", "trocar-porteiro", "poppler", "não abre página",
                                    "**não** cobre", "anexo_omitido", "canal de saída de dados", "cinco execuções são amostra",
                                    "Parada", "não baixa nem entrega arquivo", "pior caso", "regras-modelo.txt", "cala a Persona",
                                    "lista de processos", "Um arquivo citado de outra pessoa", "contorna a sonda",
                                    ".atento-anexos-sonda", "consulta_repetida_sem_arquivos", "A sonda prova só isso"],
    "agendar-o-tick.md": ["Trava de execução", "teto de tempo", "Parada de Emergência", "flock -n", "timeout 110",
                          "TimeoutStartSec", "castor", "ultimo_tick_ok_ms", "XDG_RUNTIME_DIR"],
}

# hash de cada bloco que o guia copia de uma medição (a pasta do projeto, que não existe no CI, guarda os arquivos)
HASH_DOS_BLOCOS = {
    "[Unit]\nDescription=Tick do Atento\n\n[Service]": "1b3588c139957c39511654532a5f8e856731e6e4da37690160383813b9449863",
    "[Unit]\nDescription=Tick do Atento a cada 2 minutos": "176d37dc61721535ffff9155a4ee0cf17f078bf0010025616b9f5d10ba0b28e3",
    "*/2 * * * * flock -n": "29a38cc92489a8df1a9204a4d74166caba43c10b32f450c6cee0b9267b0cf723",
}


class GuiasDeCustomizacao(unittest.TestCase):
    def guia(self, nome):
        return le("docs", "guias", nome)

    def test_cada_guia_termina_dizendo_como_saber_que_deu_certo(self):
        for nome in GUIAS_NOVOS:
            ultimo = self.guia(nome).rstrip().split("\n")[-1]
            self.assertTrue(ultimo.startswith("**Como saber que deu certo:**"), nome)

    def test_cada_guia_diz_o_que_precisa_dizer(self):
        for nome, termos in OBRIGATORIOS_POR_GUIA.items():
            texto = self.guia(nome)
            for termo in termos:
                self.assertIn(termo, texto, f"{nome} não traz: {termo}")

    def test_nenhum_guia_novo_diz_a_trava_sem_dizer_qual(self):
        for nome in GUIAS_NOVOS:
            solto = re.findall(r"\b[aA]s? [Tt]rava\b(?! de execução| do modelo| de arquivo)", self.guia(nome))
            self.assertEqual(solto, [], nome)

    def test_as_unidades_e_a_linha_de_cron_do_guia_sao_as_que_passaram_na_medicao(self):
        texto = self.guia("agendar-o-tick.md")
        blocos = [b for i, b in enumerate(texto.split("```")) if i % 2 == 1]
        for inicio, esperado in HASH_DOS_BLOCOS.items():
            achados = [b.split("\n", 1)[1] for b in blocos if b.split("\n", 1)[1].startswith(inicio)]
            self.assertEqual(len(achados), 1, inicio)
            self.assertEqual(hashlib.sha256(achados[0].rstrip("\n").encode()).hexdigest(), esperado, inicio)

    def test_o_guia_do_primeiro_tick_aponta_para_o_de_agendamento_e_nao_traz_cron_de_um_minuto(self):
        texto = self.guia("primeiro-tick-em-dry-run.md")
        self.assertIn("agendar-o-tick.md", texto)
        self.assertNotIn("* * * * * flock", texto)

    def test_o_guia_de_repeticao_roda_de_dentro_do_clone_e_copia_para_fora_da_configuracao(self):
        texto = self.guia("repetir-um-dia.md")
        self.assertNotIn("\npython3 -m atento repetir-dia", texto)  # sempre com PYTHONPATH=src
        self.assertIn("PYTHONPATH=src python3 -m atento repetir-dia", texto)
        self.assertIn("para fora do diretório de configuração", texto)

    def test_o_readme_aponta_para_a_entrada(self):
        self.assertIn("docs/guias/personalizar-o-atento.md", le("README.md"))


if __name__ == "__main__":
    unittest.main()


class PorteiroDocumentado(unittest.TestCase):
    """A v0.1.2 formalizada: nenhum texto do produto diz o que o porteiro antigo fazia."""

    def test_nenhum_texto_diz_so_a_pesquisa_nem_a_frase_antiga_nem_o_nome_antigo(self):
        antigo = "porteiro-" + "so-pesquisa"
        for caminho, texto in documentos():
            self.assertFalse("Não use nenhuma outra ferramenta" in texto, caminho)
            if caminho != "exemplos/grupo.py":  # o exemplo reconhece o nome antigo para o `trocar-porteiro`
                self.assertFalse(antigo in texto, caminho)
            self.assertFalse("só a pesquisa na web funciona" in texto, caminho)

    def test_a_referencia_nomeia_o_que_o_porteiro_nao_cobre(self):
        ref = dict(documentos())["docs/referencias/configuracao-de-um-grupo.md"]
        for trecho in ("redirecionamento", "DNS", "|| exit 2", "não medidos"):
            self.assertIn(trecho, ref)

    def test_o_json_da_referencia_e_o_que_o_exemplo_grava(self):
        import importlib.util
        import json as _json
        spec = importlib.util.spec_from_file_location("grupo_exemplo", os.path.join(RAIZ, "exemplos", "grupo.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ref = dict(documentos())["docs/referencias/configuracao-de-um-grupo.md"]
        blocos = [b for b in re.findall(r"```json\n(.*?)```", ref, flags=re.S) if '"permissions"' in b]
        self.assertEqual(len(blocos), 1)
        trava = _json.loads(blocos[0])
        self.assertEqual(trava["permissions"]["deny"], mod.NEGADAS)
        self.assertNotIn("WebFetch", trava["permissions"]["deny"])
        comando = trava["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertTrue(comando.endswith(" || exit 2"))
        self.assertIn(mod.HOOK, comando)

    def test_o_glossario_define_a_trava_do_modelo_com_a_pagina_publica(self):
        gl = dict(documentos())["GLOSSARIO.md"]
        definicao = gl[gl.index("**Trava do modelo**"):][:700]
        self.assertIn("abrir página pública", definicao)

    def test_todo_subcomando_do_exemplo_esta_na_referencia(self):
        exemplo = dict(documentos())["exemplos/grupo.py"]
        ref = dict(documentos())["docs/referencias/exemplo-grupo.md"]
        nomes = set(re.findall(r's\.add_parser\("([a-z-]+)"\)', exemplo))
        nomes |= set(re.findall(r'\("([a-z-]+)", [a-z_]+\)', exemplo[exemplo.index("def main"):]))
        self.assertTrue({"listar", "criar", "sondar", "ligar", "parar", "religar", "trocar-porteiro"} <= nomes, nomes)
        for nome in nomes:
            self.assertIn(f"`{nome}", ref, nome)

    def test_o_guia_diz_como_atualizar_o_porteiro_de_um_grupo_criado(self):
        guia = dict(documentos())["docs/guias/mudar-regras-e-contexto-de-um-grupo.md"]
        for trecho in ("trocar-porteiro", "devolve os dois arquivos", "outro nome", "teto de consultas"):
            self.assertIn(trecho, guia)

    def test_a_marca_de_arquivo_esta_documentada_com_o_nome_que_o_codigo_usa(self):
        from atento import bordas
        docs = dict(documentos())
        self.assertIn(bordas.MARCA_DE_ANEXOS, docs["docs/referencias/configuracao-de-um-grupo.md"])
        self.assertIn("segunda consulta", docs["docs/referencias/exemplo-grupo.md"])
        self.assertIn("`anexo_omitido`", docs["docs/guias/mudar-regras-e-contexto-de-um-grupo.md"])
        self.assertIn("**Anexo entregue**", docs["GLOSSARIO.md"])
