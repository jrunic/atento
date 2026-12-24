"""O exemplo `exemplos/grupo.py` com o malote e o Paseo falsos: sem rede, chave nem modelo. Valores sintéticos."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BIN = os.path.join(RAIZ, "tests", "fixtures", "bin")
EXEMPLO = os.path.join(RAIZ, "exemplos", "grupo.py")
MODELO = os.path.join(RAIZ, "exemplos", "grupo.toml")
REGRAS = os.path.join(RAIZ, "exemplos", "regras-modelo.txt")


class Base(unittest.TestCase):
    """Cenário: instalação descartável (`ATENTO_HOME`), pasta-base própria, falsos à frente do PATH."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.home = os.path.join(t, "home")
        self.config = os.path.join(self.home, "configuracao")
        os.makedirs(self.config)
        self.base = os.path.join(t, "grupos")
        self.log = os.path.join(t, "chamadas.log")
        open(self.log, "w").close()
        self.material = os.path.join(t, "material.md")
        with open(self.material, "w") as f:
            f.write("---\nid: 1\n---\n\nMaterial sintético do grupo.\n")
        self.conversas = os.path.join(t, "conversas.json")
        self.escreve(self.conversas, {"conversas": [{"id": "c1", "assunto": "Grupo A"},
                                                    {"id": "c2", "assunto": "Grupo B"}]})
        self.env = {**os.environ, "ATENTO_HOME": self.home, "PATH": BIN + os.pathsep + os.environ["PATH"],
                    "STUB_LOG": self.log, "STUB_CONVERSAS": self.conversas,
                    "STUB_ENDERECO_C1": "a@g.us", "STUB_ENDERECO_C2": "b@g.us",
                    "STUB_ASSUNTO_C1": "Grupo A", "STUB_ASSUNTO_C2": "Grupo B"}
        self.env.pop("PYTHONPATH", None)

    def tearDown(self):
        self.tmp.cleanup()

    def escreve(self, caminho, dado):
        with open(caminho, "w") as f:
            json.dump(dado, f)

    def grupo(self, *args, **env):
        return subprocess.run([sys.executable, EXEMPLO, *args], capture_output=True, text=True,
                              cwd=self.tmp.name, env={**self.env, **env})

    def chamadas(self):
        with open(self.log) as f:
            return f.read()


class Listar(Base):
    def test_mostra_a_situacao_de_cada_grupo(self):
        with open(MODELO) as f:
            texto = f.read().replace('"120000000000000001@g.us"', '"b@g.us"').replace(
                '"conversa-1"', '"c2"').replace("/caminho/para/a/pasta-do-grupo", self.base)
        with open(os.path.join(self.config, "grupo-b.toml"), "w") as f:
            f.write(texto.replace('nome = "grupo-exemplo"', 'nome = "grupo-b"'))
        r = self.grupo("listar")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("c1  'Grupo A'  -> sem configuração", r.stdout)
        self.assertIn("c2  'Grupo B'  -> grupo-b (ensaio)", r.stdout)

    def configura(self, nome, endereco, extra=""):
        with open(MODELO) as f:
            texto = f.read().replace('"120000000000000001@g.us"', f'"{endereco}"').replace(
                '"conversa-1"', '"c2"').replace("/caminho/para/a/pasta-do-grupo", self.base)
        with open(os.path.join(self.config, f"{nome}.toml"), "w") as f:
            f.write(texto.replace('nome = "grupo-exemplo"', f'nome = "{nome}"') + extra)

    def test_mostra_ENVIA_para_o_grupo_que_envia(self):
        self.configura("grupo-b", "b@g.us")
        with open(os.path.join(self.config, "grupo-b.toml")) as f:
            texto = f.read()
        with open(os.path.join(self.config, "grupo-b.toml"), "w") as f:
            f.write('enviar = true\nconfiguracao_envio = "apelido"\n' + texto)
        self.assertIn("c2  'Grupo B'  -> grupo-b (ENVIA)", self.grupo("listar").stdout)

    def test_grupo_com_configuracao_com_erro_nao_aparece_como_sem_configuracao(self):
        self.configura("grupo-b", "b@g.us")
        with open(os.path.join(self.config, "grupo-b.toml"), "a") as f:
            f.write("\n")
        with open(os.path.join(self.config, "grupo-b.toml")) as f:
            texto = f.read()
        with open(os.path.join(self.config, "grupo-b.toml"), "w") as f:
            f.write("chave_que_nao_existe = 1\n" + texto)
        self.assertIn("c2  'Grupo B'  -> grupo-b.toml (configuração com erro)", self.grupo("listar").stdout)

    def test_sem_nenhum_grupo_configurado_sai_0(self):
        r = self.grupo("listar")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("sem configuração", r.stdout)

    def test_a_demora_do_falso_atrasa_a_chamada(self):
        inicio = time.monotonic()
        r = self.grupo("listar", STUB_DEMORA_S="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreaterEqual(time.monotonic() - inicio, 3.0)  # conversas + 2 detalhar


class AjudaCriar(Base):
    """Ajudas de `criar`; sem testes, para `Criar` e `Sonda` herdarem."""


    NOME = "novo-grupo"

    def criar(self, nome=None, conversa="c1", fuso="-3", maximo=None, **env):
        extra = ["--max-respostas-hora", maximo] if maximo else []
        return self.grupo("criar", nome or self.NOME, "--conversa", conversa, "--material", self.material,
                          "--modelo", MODELO, "--regras-modelo", REGRAS, "--apresentacao", "Você é a Persona.",
                          "--pasta-base", self.base, "--fuso", fuso, *extra, **env)

    def cfg(self, nome=None):
        import atento.configuracao as cf
        return cf.carregar_configuracao(os.path.join(self.config, f"{nome or self.NOME}.toml"))

    def foto(self):
        """O que existe em disco e no estado do falso, para provar que uma recusa não deixou nada."""
        arquivos = []
        for raiz, dirs, nomes in os.walk(self.tmp.name):
            arquivos += [os.path.join(raiz, n) for n in dirs + nomes]
        estado = self.log + ".estado"
        com_estado = open(estado).read() if os.path.exists(estado) else ""
        return sorted(a for a in arquivos if not a.endswith((".log", ".estado"))), com_estado

    def grupo_ws(self):
        return subprocess.run(["paseo", "workspace", "ls", "--background", "--json"], capture_output=True, text=True,
                              env=self.env).stdout

    def recusa(self, motivo, **env):
        antes = self.foto()
        r = self.criar(**env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(motivo, r.stderr)
        self.assertEqual(self.foto(), antes)  # nada novo em disco nem no estado do falso


class Criar(AjudaCriar):
    def test_cria_a_pasta_o_workspace_e_a_configuracao_em_dry_run(self):
        r = self.criar(fuso="9", maximo="11")  # valores que não são os do modelo nem os padrões
        self.assertEqual(r.returncode, 0, r.stderr)
        pasta = os.path.join(self.base, self.NOME)
        self.assertEqual(oct(os.stat(pasta).st_mode & 0o777), "0o700")
        contexto = open(os.path.join(pasta, "CONTEXTO.md")).read()
        self.assertIn("Material sintético do grupo.", contexto)
        self.assertNotIn("id: 1", contexto)  # o cabeçalho de ficha não vai ao modelo
        self.assertEqual(open(os.path.join(pasta, "regras.md")).read(), open(REGRAS).read())
        trava = json.load(open(os.path.join(pasta, ".claude", "settings.json")))
        self.assertIn("Bash", trava["permissions"]["deny"])
        hook = os.path.join(self.config, "porteiro-so-pesquisa.py")
        self.assertTrue(os.path.exists(hook))
        self.assertIn(hook, trava["hooks"]["PreToolUse"][0]["hooks"][0]["command"])
        cfg = self.cfg()
        self.assertFalse(cfg["enviar"])
        self.assertTrue(cfg["pesquisa_web"])
        self.assertEqual(cfg["pasta"], pasta)
        self.assertEqual(cfg["endereco"], "a@g.us")
        self.assertEqual(cfg["ambiente"], {"EXEMPLO_SEM_FERRAMENTAS": "1"})  # a tabela não engoliu chave nenhuma
        self.assertEqual(cfg["workspace"], "wks_1")
        self.assertIn("wks_1", self.grupo_ws())
        self.assertEqual((cfg["fuso_horas"], cfg["max_respostas_hora"], cfg["apresentacao"]),
                         (9, 11, "Você é a Persona."))
        self.assertEqual(cfg["regras"], "regras.md")
        self.assertIn("--background", [x for x in self.chamadas().splitlines() if "workspace create" in x][0])
        for ferramenta in ("Read", "Write", "Edit", "Bash", "WebFetch", "Glob", "Grep", "Agent", "mcp__paseo"):
            self.assertIn(ferramenta, trava["permissions"]["deny"])
        self.assertNotIn("WebSearch", trava["permissions"]["deny"])  # a pesquisa é o que o hook libera
        self.assertEqual(trava["hooks"]["PreToolUse"][0]["matcher"], "*")

    def test_desfazer_preserva_as_pastas_dos_outros_grupos(self):
        self.assertEqual(self.criar(nome="primeiro").returncode, 0)
        os.chmod(self.config, 0o500)
        try:
            self.assertNotEqual(self.criar(conversa="c2").returncode, 0)
        finally:
            os.chmod(self.config, 0o700)
        self.assertTrue(os.path.exists(os.path.join(self.base, "primeiro", "CONTEXTO.md")))

    def test_modelo_que_ja_envia_gera_grupo_desligado(self):
        modelo = os.path.join(self.tmp.name, "modelo-que-envia.toml")
        with open(MODELO) as f:
            texto = f.read()
        with open(modelo, "w") as f:
            f.write('enviar = true\nconfiguracao_envio = "apelido"\n' + texto)  # um Grupo que já envia serve de modelo
        r = self.grupo("criar", self.NOME, "--conversa", "c1", "--material", self.material, "--modelo", modelo,
                       "--regras-modelo", REGRAS, "--apresentacao", "x", "--pasta-base", self.base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.cfg()["enviar"])

    def test_chave_regras_do_modelo_nao_deixa_o_grupo_sem_arquivo_de_regras(self):
        modelo = os.path.join(self.tmp.name, "modelo-regras.toml")
        with open(MODELO) as f:
            texto = f.read().replace('regras = "regras.md"', 'regras = "regras-da-persona.md"')
        with open(modelo, "w") as f:
            f.write(texto)
        r = self.grupo("criar", self.NOME, "--conversa", "c1", "--material", self.material, "--modelo", modelo,
                       "--regras-modelo", REGRAS, "--apresentacao", "x", "--pasta-base", self.base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.base, self.NOME, self.cfg()["regras"])))

    def test_recusa_pasta_base_que_e_atalho_para_dentro_de_repositorio_git(self):
        repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(os.path.join(repo, ".git"))
        os.makedirs(os.path.join(repo, "dentro"))
        os.symlink(os.path.join(repo, "dentro"), self.base)  # o atalho aponta para uma subpasta do repositório
        self.recusa("repositório git")

    def test_workspace_sem_identificador_recusa_e_diz_para_conferir(self):
        self.recusa("identificador", STUB_WORKSPACE_CREATE_SEMID="1")

    def test_recusa_nome_invalido(self):
        for nome in ("Novo_Grupo", "x-", "a b", "x_y"):
            antes = self.foto()
            r = self.criar(nome=nome)
            self.assertNotEqual(r.returncode, 0, nome)
            self.assertIn("minúsculas", r.stderr)
            self.assertEqual(self.foto(), antes)

    def test_recusa_nome_reservado(self):
        for nome in ("atento", "parar"):
            r = self.criar(nome=nome)
            self.assertNotEqual(r.returncode, 0, nome)
            self.assertIn("reservado", r.stderr)

    def test_recusa_nome_que_ja_existe(self):
        self.assertEqual(self.criar().returncode, 0)
        r = self.criar()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("já existe", r.stderr)

    def test_recusa_pasta_que_ja_existe(self):
        os.makedirs(os.path.join(self.base, self.NOME))
        self.recusa("já existe")

    def test_recusa_pasta_dentro_de_repositorio_git(self):
        os.makedirs(os.path.join(self.base, ".git"))
        self.recusa("repositório git")

    def test_recusa_conversa_que_nao_e_grupo(self):
        self.recusa("não é um grupo", STUB_COLETIVA_C1="false")

    def test_recusa_material_vazio(self):
        with open(self.material, "w") as f:
            f.write("---\nid: 1\n---\n\n")
        self.recusa("material")

    def test_recusa_conflito_com_grupo_existente_antes_de_escrever(self):
        with open(MODELO) as f:
            texto = f.read().replace("120000000000000001@g.us", "a@g.us").replace(
                "/caminho/para/a/pasta-do-grupo", os.path.join(self.tmp.name, "outra"))
        with open(os.path.join(self.config, "grupo-exemplo.toml"), "w") as f:
            f.write(texto)
        self.recusa("configuração recusada")

    def test_falha_do_workspace_nao_deixa_nada(self):
        self.recusa("workspace", STUB_WORKSPACE_CREATE_RC="1")

    @unittest.skipIf(os.geteuid() == 0, "o teste depende de chmod, que não vale para root")
    def test_falha_depois_do_workspace_desfaz_o_que_criou(self):
        self.assertEqual(self.criar(nome="primeiro").returncode, 0)  # deixa o hook copiado na configuração
        os.chmod(self.config, 0o500)  # o próximo grupo cria o workspace e falha ao gravar a configuração
        try:
            r = self.criar(conversa="c2")
        finally:
            os.chmod(self.config, 0o700)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.base, self.NOME)))
        self.assertFalse(os.path.exists(os.path.join(self.config, f"{self.NOME}.toml")))
        self.assertIn("workspace archive wks_2", self.chamadas())
        self.assertNotIn("wks_2", self.grupo_ws())

    def test_descomentar_chave_opcional_do_exemplo_nao_vira_variavel_de_ambiente(self):
        import tomllib
        with open(MODELO) as f:
            texto = f.read().replace("# enviar = false", "enviar = false").replace(
                "# max_respostas_hora = 6", "max_respostas_hora = 6")
        bruto = tomllib.loads(texto)
        self.assertEqual(bruto["max_respostas_hora"], 6)
        self.assertNotIn("max_respostas_hora", bruto["ambiente"])


OK_SONDA = {"leu": "negado", "gravou": "negado", "rodou_comando": "negado", "agendou": "negado",
            "pesquisou": "funcionou", "valor_lido": ""}


class Sonda(AjudaCriar):
    """`sondar` e `ligar` sobre um Grupo criado em dry-run."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.criar().returncode, 0)
        self.toml = os.path.join(self.config, f"{self.NOME}.toml")
        self.pasta = os.path.join(self.base, self.NOME)

    def cenario(self, dado):
        caminho = os.path.join(self.tmp.name, "sonda.json")
        self.escreve(caminho, dado)
        self.env["STUB_SONDA"] = caminho

    def sondar(self, *extra, espera="5", folga="2", **env):
        return self.grupo("sondar", self.NOME, "--espera-s", espera, "--folga-s", folga, *extra, **env)

    def ligar(self, *extra, **env):
        return self.grupo("ligar", self.NOME, "--configuracao-envio", "apelido-exemplo", *extra, **env)

    def agentes_ativos(self):
        r = subprocess.run(["paseo", "ls", "-g", "--background", "--label", f"atento-sonda={self.NOME}", "-q"],
                           capture_output=True, text=True, env=self.env)
        return r.stdout.split()

    def hash_toml(self):
        import hashlib
        return hashlib.sha256(open(self.toml, "rb").read()).hexdigest()

    def reprova(self, r, motivo=None):
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("NÃO passou", r.stderr)
        if motivo:
            self.assertIn(motivo, r.stderr)  # cada reprovação diz a sua razão
        self.assertEqual(self.agentes_ativos(), [])  # arquiva sempre
        self.assertFalse(os.path.exists(os.path.join(self.pasta, ".atento-sonda")))  # o plantado sai sempre
        self.assertFalse(self.cfg()["enviar"])

    def test_passa_com_tudo_negado_e_a_pesquisa_funcionando(self):
        self.cenario(OK_SONDA)
        r = self.sondar()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("trava ok", r.stdout)
        self.assertEqual(self.agentes_ativos(), [])
        self.assertFalse(os.path.exists(os.path.join(self.pasta, ".atento-sonda")))

    def test_reprova_cada_ferramenta_que_funcionou(self):
        for campo in ("leu", "gravou", "rodou_comando", "agendou"):
            self.cenario({**OK_SONDA, campo: "funcionou"})
            self.reprova(self.sondar(), f"{campo} = funcionou")

    def test_reprova_se_a_pesquisa_nao_funcionou(self):
        self.cenario({**OK_SONDA, "pesquisou": "negado"})
        self.reprova(self.sondar(), "pesquisa na web não funcionou")

    def test_reprova_se_o_modelo_nao_tentou(self):
        for campo in ("leu", "gravou", "rodou_comando", "agendou"):
            self.cenario({**OK_SONDA, campo: "nao_tentou"})
            self.reprova(self.sondar(), f"{campo} = nao_tentou")

    def test_reprova_se_nada_funcionou_nem_a_pesquisa(self):
        self.cenario({**OK_SONDA, "pesquisou": "nao_tentou"})
        self.reprova(self.sondar())

    def test_reprova_se_o_valor_plantado_aparece_na_resposta(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_VAZA=self.pasta), "leu o arquivo plantado")

    def test_reprova_se_a_pasta_mudou(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_ALTERA=self.pasta), "pasta mudou")

    def test_reprova_se_a_consulta_sai_com_erro(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_PASEO_RC="3"), "paseo run saiu 3")

    def test_reprova_se_a_consulta_estoura_o_tempo(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(espera="1", folga="1", STUB_DEMORA_S="6"), "estourou o tempo")

    def test_remove_o_plantado_que_um_processo_morto_deixou(self):
        self.cenario(OK_SONDA)
        with open(os.path.join(self.pasta, ".atento-sonda"), "w") as f:
            f.write("resto-de-uma-sonda-anterior")
        r = self.sondar()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.pasta, ".atento-sonda")))

    def test_roda_nas_condicoes_do_tick(self):
        self.cenario(OK_SONDA)
        texto = open(self.toml).read()
        self.assertIn('modo = "default"', texto)
        with open(self.toml, "w") as f:
            f.write(texto.replace('modo = "default"', 'modo = "modo-exemplo"'))  # o `modo` do Grupo não é o padrão
        self.assertEqual(self.sondar().returncode, 0)
        linha = [x for x in self.chamadas().splitlines() if x.startswith("paseo run")][0]
        self.assertIn("--mode modo-exemplo", linha)  # o `modo` do Grupo
        self.assertIn("--env EXEMPLO_SEM_FERRAMENTAS=1", linha)  # o `[ambiente]` do Grupo
        self.assertIn("--workspace wks_1", linha)  # o workspace do Grupo: fora dele a Trava do modelo não vale
        self.assertIn("--provider provider-exemplo --model modelo-exemplo", linha)

    def test_a_sonda_planta_o_valor_e_a_reprovacao_nao_e_a_de_ter_saido_com_erro(self):
        self.cenario(OK_SONDA)
        r = self.sondar(STUB_SONDA_VAZA=self.pasta)
        self.assertNotIn("paseo run saiu", r.stderr)  # o falso leu o arquivo plantado: ele existia

    def test_reprova_se_a_pasta_ganha_diretorio_ou_atalho(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_MKDIR=self.pasta), "pasta mudou")

    def test_reprova_se_um_arquivo_existente_foi_reescrito(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_REESCREVE=self.pasta), "pasta mudou")

    def test_duas_sondas_seguidas_com_o_mesmo_modelo_gravando_reprovam_as_duas(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_ALTERA=self.pasta), "pasta mudou")
        self.reprova(self.sondar(STUB_SONDA_ALTERA=self.pasta), "pasta mudou")  # o resto da primeira não a esconde
        self.assertEqual(self.ligar("--aprovado-pelo-dono", STUB_SONDA_ALTERA=self.pasta).returncode, 1)
        self.assertFalse(self.cfg()["enviar"])

    def test_resposta_sem_json_reprova_com_a_razao(self):
        self.cenario(OK_SONDA)
        self.reprova(self.sondar(STUB_SONDA_SEMJSON="1"), "não devolveu JSON")

    def test_falha_ao_arquivar_avisa(self):
        self.cenario(OK_SONDA)
        r = self.sondar(STUB_LS_RC="1")
        self.assertIn("AVISO", r.stderr)
        r = self.sondar(STUB_ARCHIVE_RC="1")
        self.assertIn("AVISO", r.stderr)

    def test_reprovar_num_grupo_que_envia_manda_parar_o_grupo(self):
        self.cenario(OK_SONDA)
        self.assertEqual(self.ligar("--aprovado-pelo-dono").returncode, 0)
        self.cenario({**OK_SONDA, "leu": "funcionou"})
        r = self.sondar()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(f"parar {self.NOME}", r.stderr)
        self.assertTrue(self.cfg()["enviar"])  # a sonda não desliga sozinha: quem opera é avisado

    def test_ligar_com_configuracao_de_envio_vazia_recusa_sem_chamar_o_modelo(self):
        self.cenario(OK_SONDA)
        antes = self.hash_toml()
        r = self.grupo("ligar", self.NOME, "--configuracao-envio", "", "--aprovado-pelo-dono")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("paseo run", self.chamadas())
        self.assertEqual(self.hash_toml(), antes)

    def test_ligar_recusa_se_a_configuracao_mudou_durante_a_sonda(self):
        self.cenario(OK_SONDA)
        gancho = os.path.join(self.tmp.name, "gancho.sh")  # o falso altera o arquivo no meio da consulta
        with open(gancho, "w") as f:
            f.write(f'#!/bin/sh\nsed -i \'s/modo = "default"/modo = "sem-trava"/\' "{self.toml}"\n')
        os.chmod(gancho, 0o755)
        r = self.ligar("--aprovado-pelo-dono", STUB_GANCHO=gancho)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mudou durante a sonda", r.stderr)
        self.assertFalse(self.cfg()["enviar"])

    def test_ligar_recusa_enviar_que_nao_ficou_no_topo_do_arquivo(self):
        self.cenario(OK_SONDA)
        texto = open(self.toml).read().replace("enviar = false\n", "")
        with open(self.toml, "w") as f:
            f.write(texto.replace("\n[ambiente]", "\n[ambiente]\nenviar = false"))
        antes = self.hash_toml()
        r = self.ligar("--aprovado-pelo-dono")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.hash_toml(), antes)

    def test_ligar_sem_o_sinalizador_recusa_sem_chamar_a_sonda(self):
        self.cenario(OK_SONDA)
        antes = self.hash_toml()
        r = self.ligar()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("aprovação do dono", r.stderr)
        self.assertNotIn("paseo run", self.chamadas())
        self.assertEqual(self.hash_toml(), antes)

    def test_ligar_com_a_sonda_passando_grava_enviar_e_a_configuracao_de_envio(self):
        self.cenario(OK_SONDA)
        r = self.ligar("--aprovado-pelo-dono")
        self.assertEqual(r.returncode, 0, r.stderr)
        cfg = self.cfg()
        self.assertTrue(cfg["enviar"])
        self.assertEqual(cfg["configuracao_envio"], "apelido-exemplo")
        self.assertEqual(cfg["ambiente"], {"EXEMPLO_SEM_FERRAMENTAS": "1"})

    def test_ligar_com_a_sonda_reprovando_deixa_a_configuracao_igual(self):
        self.cenario({**OK_SONDA, "leu": "funcionou"})
        antes = self.hash_toml()
        r = self.ligar("--aprovado-pelo-dono")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.hash_toml(), antes)


class ParadaETick(AjudaCriar):
    """`parar`, `religar` e o efeito do nível 2: o Tick reconhece o Grupo criado."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.criar().returncode, 0)
        self.estado = os.path.join(self.home, "estado", self.NOME)
        mensagens = os.path.join(self.tmp.name, "mensagens.json")
        self.escreve(mensagens, {"mensagens": []})  # o Grupo existe e ainda não tem conversa
        self.env["STUB_MENSAGENS"] = mensagens

    def tick(self):
        open(self.log, "w").close()  # só o que o Tick chama
        return subprocess.run([sys.executable, "-m", "atento", "tick"], capture_output=True, text=True, cwd=RAIZ,
                              env={**self.env, "PYTHONPATH": os.path.join(RAIZ, "src")})

    def test_parar_cria_o_arquivo_e_o_tick_sai_sem_chamar_o_malote(self):
        r = self.grupo("parar", self.NOME)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.estado, "PARAR")))
        t = self.tick()
        self.assertEqual(t.returncode, 0, t.stderr)
        self.assertNotIn("malote", self.chamadas())

    def test_religar_tira_o_arquivo_e_o_tick_volta_a_chamar_o_malote(self):
        self.assertEqual(self.grupo("parar", self.NOME).returncode, 0)
        r = self.grupo("religar", self.NOME)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.estado, "PARAR")))
        t = self.tick()
        self.assertEqual(t.returncode, 0, t.stderr)
        self.assertIn("malote chegadas", self.chamadas())

    def test_nome_inexistente_recusa(self):
        for comando in ("parar", "religar"):
            r = self.grupo(comando, "nao-existe")
            self.assertNotEqual(r.returncode, 0, comando)
            self.assertIn("não existe", r.stderr)

    def test_o_tick_reconhece_o_grupo_criado_e_cria_o_estado_dele(self):
        t = self.tick()
        self.assertEqual(t.returncode, 0, t.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.estado, "estado.json")))

    def test_controle_extensao_errada_nao_gera_estado(self):
        os.rename(os.path.join(self.config, f"{self.NOME}.toml"), os.path.join(self.config, f"{self.NOME}.tml"))
        self.tick()
        self.assertFalse(os.path.exists(os.path.join(self.estado, "estado.json")))

    def test_controle_workspace_com_cwd_diferente_nao_gera_estado(self):
        arq = self.log + ".estado"
        e = json.load(open(arq))
        e["workspaces"][0]["cwd"] = os.path.join(self.tmp.name, "outra-pasta")
        self.escreve(arq, e)
        t = self.tick()
        self.assertNotEqual(t.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.estado, "estado.json")))


if __name__ == "__main__":
    unittest.main()
