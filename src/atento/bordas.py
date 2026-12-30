"""Bordas reais: malote (leitura) e Paseo (modelo). Só subprocesso e arquivo.

O erro nunca leva a saída dos subprocessos: ela pode conter texto de mensagem. Levam o comando, o código
de saída e a categoria.
"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import time

from . import anexos as an
from . import conversao
from . import estado as est
from .configuracao import FOLGA_DA_CHAMADA_S, RESERVA_DO_FIM_S
from .erros import ErroAtento, ErroEnvioPermanente, ErroMarcadorExpirado

TIMEOUT_MALOTE_S = 25
MARCA_DE_ANEXOS = ".atento-anexos-em-consulta"  # na pasta do Grupo, enquanto uma consulta leva arquivo: o porteiro nega WebFetch
MARCA_DA_SONDA = ".atento-anexos-sonda"        # a da sonda do exemplo: o porteiro a trata igual, e o Tick nunca a toca


def orcamento_dos_anexos(cfg, restante_s):
    """Quanto o preparo dos anexos pode gastar: o orçamento do Grupo, limitado ao que sobra do prazo depois de reservar
    o tempo do modelo (a espera dele, a folga da chamada) e o do fim do Tick. Pode ser zero."""
    reserva = cfg["espera_do_modelo_s"] + FOLGA_DA_CHAMADA_S + RESERVA_DO_FIM_S
    return max(0, min(cfg["anexo_orcamento_s"], restante_s - reserva))
LIMITE_JANELA = 500
LIMITE_PAGINA_DIARIO = 500
LIMITE_PAGINA_DIA = 500
MAX_PAGINAS_DIA = 200
NOMES_TTL_S = 12 * 3600
CODIGO_MARCADOR_EXPIRADO = 8  # o malote distingue o marcador expirado (410) com este código de saída
CODIGOS_PERMANENTES = (2, 3, 6)  # invocação errada, credencial recusada, uso errado da API: repetir não cura


class Prazo:
    """Prazo total do Tick: toda chamada de subprocesso usa o que sobrou dele."""

    def __init__(self, segundos):
        self.fim = time.monotonic() + segundos

    def restante(self):
        return self.fim - time.monotonic()


def listar_workspaces(prazo):
    """Os workspaces do Paseo, inclusive os em background (a listagem sem a opção não os traz): {identificador:
    diretório}. Uma chamada por Tick, para todos os Grupos."""
    restante = prazo.restante()
    if restante <= 0:
        raise ErroAtento("prazo estourado ao listar os workspaces do Paseo")
    try:
        r = subprocess.run(["paseo", "workspace", "ls", "--background", "--json"], capture_output=True, text=True,
                           timeout=min(30, restante))
    except subprocess.TimeoutExpired:
        raise ErroAtento("paseo workspace ls estourou o tempo")
    except FileNotFoundError:
        raise ErroAtento("paseo não está no PATH")
    if r.returncode != 0:
        raise ErroAtento(f"paseo workspace ls saiu {r.returncode}")
    try:
        return {w["workspaceId"]: w["cwd"] for w in json.loads(r.stdout)}
    except (ValueError, KeyError, TypeError):
        raise ErroAtento("paseo workspace ls devolveu saída fora do formato esperado")


def iso(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


SEM_TRANSCRICAO_A_ESPERAR = ("concluida", "falhou", "fora-de-escopo")


def com_audio(m):
    """Mensagem sem texto e com áudio: a transcrição concluída é o texto; sem estado final, fica marcada para o
    plano decidir se espera."""
    audios = [a for a in m.get("anexos") or [] if a.get("tipo") == "audio"]
    if m.get("conteudo") or not audios:
        return m
    ts = [a.get("transcricao") or {} for a in audios]
    texto = " ".join(t["texto"].strip() for t in ts if t.get("estado") == "concluida" and (t.get("texto") or "").strip())
    pendente = any(t.get("estado") not in SEM_TRANSCRICAO_A_ESPERAR for t in ts)
    return {**m, "conteudo": f"[áudio transcrito] {texto}" if texto else m.get("conteudo"),
            "aguardando_transcricao": pendente}


def texto_vigente(m):
    """O texto da última edição vale sobre o original, mesmo vazio (legenda apagada)."""
    return com_audio({**m, "conteudo": m["textoAtual"] if "textoAtual" in m else m.get("conteudo")})


class Leitura:
    """O que o Atento faz no mundo sem enviar nada: ler o malote, consultar o modelo, arquivar o agente descartável,
    ler as regras do Grupo e saber da Parada. O Tick e a repetição de um dia a usam; só `Reais` envia."""

    ROTULO = "atento"  # o rótulo dos agentes descartáveis do Tick; a repetição usa outro

    def __init__(self, cfg, estado, prazo, agora_ms):
        self.cfg, self.estado, self.prazo, self.agora_ms = cfg, estado, prazo, agora_ms

    def _rodar(self, args, timeout, cwd=None):
        restante = self.prazo.restante()
        if restante <= 0:
            raise ErroAtento("prazo total do Tick estourado")
        try:
            return subprocess.run(args, capture_output=True, text=True, cwd=cwd,
                                  timeout=min(timeout, restante))
        except subprocess.TimeoutExpired:
            raise ErroAtento(f"{args[0]} estourou o tempo")
        except FileNotFoundError:
            raise ErroAtento(f"{args[0]} não está no PATH")
        except (OSError, ValueError) as e:  # argumento longo demais (E2BIG), byte nulo no pedido
            raise ErroAtento(f"{args[0]} não rodou ({type(e).__name__})")

    def _malote(self, *args):
        r = self._rodar(["malote", *args, "--json"], TIMEOUT_MALOTE_S)
        if r.returncode != 0:
            if r.returncode == CODIGO_MARCADOR_EXPIRADO:
                raise ErroMarcadorExpirado(f"malote {args[0]} saiu {r.returncode}: marcador expirado")
            raise ErroAtento(f"malote {args[0]} saiu {r.returncode}")
        try:
            return json.loads(r.stdout[r.stdout.index("{"):])
        except ValueError:
            raise ErroAtento(f"malote {args[0]} devolveu saída que não é JSON")

    def midia(self, anexo_id, caminho, timeout=None):
        """Baixa os bytes de um anexo para `caminho` (`malote midia`, só no modo rede), em no máximo `timeout`
        segundos. O código de saída do malote diz o resto (404 sem bytes, 413 grande demais, 502 remoto fora):
        qualquer falha levanta ErroAtento."""
        r = self._rodar(["malote", "midia", anexo_id, "--saida", caminho],
                        TIMEOUT_MALOTE_S if timeout is None else min(timeout, TIMEOUT_MALOTE_S))
        if r.returncode != 0:
            raise ErroAtento(f"malote midia saiu {r.returncode}")

    def _campo(self, resposta, chave, comando):
        try:
            return resposta[chave]
        except (KeyError, TypeError):
            raise ErroAtento(f"malote {comando} devolveu resposta sem o campo esperado")

    def verificar(self):
        """Guarda: a conversa lida é o Grupo do endereço configurado."""
        d = self._malote("detalhar", "--conversa", self.cfg["conversa_id"])
        if d.get("endereco") != self.cfg["endereco"]:
            raise ErroAtento(f"a conversa {self.cfg['conversa_id']} não é o Grupo configurado")

    def nomes(self):
        """autorId -> primeiro nome, em cache no estado (a lista de participantes passa de 2 MB)."""
        e = self.estado
        if e.get("nomes") and self.agora_ms - e.get("nomes_em", 0) < NOMES_TTL_S * 1000:
            return e["nomes"]
        p = self._campo(self._malote("participantes", "--conversa", self.cfg["conversa_id"]), "presenca",
                        "participantes")
        mapa = {}
        for lista in ("presentes", "sairamAntes", "aindaNaoEntraram", "semInformacao"):
            for a in p.get(lista, []):
                nome = (a.get("nome") or "").split("|")[0].strip()
                if nome and nome[0].isalpha():
                    for k in (a.get("identificadorId"), a.get("pessoaId")):
                        if k:
                            mapa[k] = nome
        e["nomes"], e["nomes_em"] = mapa, self.agora_ms
        return mapa

    def anexos(self, plano, msgs):
        """Escolhe, baixa e converte os anexos da consulta (ver `anexos.escolher` e `conversao.preparar`) e grava a marca
        que faz o porteiro negar `WebFetch` enquanto a consulta leva arquivo. Cada entrada traz a `mensagemId`."""
        cfg = self.cfg
        escolha = an.escolher(cfg, [m for m, _ in plano["cands"]], msgs)
        de = {u["id"]: u["mensagemId"] for u in escolha["entregues"]}
        orcamento = orcamento_dos_anexos(cfg, self.prazo.restante())
        if orcamento <= 0:
            feito = {"imagens": [], "textos": [], "omitidos": [
                {"id": u["id"], "motivo": "tempo esgotado", "para": u["para"]} for u in escolha["entregues"]]}
        else:
            feito = conversao.preparar({**cfg, "anexo_orcamento_s": orcamento}, escolha["entregues"],
                                       os.path.join(est.diretorio_de_estado(cfg), "anexos"), self.midia)
        for lista in feito.values():
            for e in lista:
                e.setdefault("mensagemId", de.get(e["id"]))
        feito["omitidos"] = escolha["omitidos"] + feito["omitidos"]
        if feito["imagens"] or feito["textos"]:
            try:
                with open(os.path.join(cfg["pasta"], MARCA_DE_ANEXOS), "w"):
                    pass
            except OSError:
                raise ErroAtento("não gravou a marca dos anexos")
        return feito

    def limpar_anexos(self, manter_marca=False):
        """Apaga o que o preparo deixou na pasta de anexos do Grupo e, salvo `manter_marca`, a marca. A marca fica
        quando o agente da consulta pode ainda estar vivo (o arquivamento falhou): ele ainda não pode abrir página."""
        if not manter_marca:
            try:
                os.unlink(os.path.join(self.cfg["pasta"], MARCA_DE_ANEXOS))
            except OSError:
                pass
        for nome in conversao.esvaziar(os.path.join(est.diretorio_de_estado(self.cfg), "anexos")):
            print(f"atento: grupo {self.cfg['nome']}: não apagou {nome} da pasta de anexos", file=sys.stderr)

    def consultar(self, pedido, esquema, imagens=()):
        cfg = self.cfg
        with tempfile.TemporaryDirectory() as d:
            arquivo = os.path.join(d, "esquema.json")
            with open(arquivo, "w") as f:
                json.dump(esquema, f)
            args = ["paseo", "run", "--provider", cfg["provider"], "--model", cfg["modelo"],
                    "--workspace", cfg["workspace"], "--mode", cfg["modo"],
                    "--title", f"atento {cfg['nome']} (descartável)", "--label", f"{self.ROTULO}={cfg['nome']}",
                    "--wait-timeout", f"{cfg['espera_do_modelo_s']}s", "--output-schema", arquivo]
            for chave, valor in cfg["ambiente"].items():
                args += ["--env", f"{chave}={valor}"]
            for caminho in imagens:
                args += ["--image", caminho]
            args.append(pedido)
            r = self._rodar(args, cfg["espera_do_modelo_s"] + 15, cwd=d)
        if r.returncode != 0:
            raise ErroAtento(f"paseo run saiu {r.returncode}")
        try:
            return json.loads(r.stdout)
        except ValueError:
            raise ErroAtento("o modelo devolveu saída que não é JSON")

    def arquivar(self):
        """Arquiva (inclusive o que ainda roda) os agentes do Atento, em qualquer diretório. Falha ao
        arquivar não derruba o Tick, mas fala no erro padrão: agente sobrando é o sintoma que o dry-run mede."""
        r = self._rodar(["paseo", "ls", "-g", "--background", "--label", f"{self.ROTULO}={self.cfg['nome']}", "-q"], 30)
        if r.returncode != 0:
            print(f"atento: grupo {self.cfg['nome']}: paseo ls saiu {r.returncode}", file=sys.stderr)
            return False
        completo = True
        for ident in r.stdout.split():
            a = self._rodar(["paseo", "agent", "archive", "--force", ident], 30)
            if a.returncode != 0:
                completo = False
                print(f"atento: grupo {self.cfg['nome']}: não arquivou o agente {ident} (saída {a.returncode})",
                      file=sys.stderr)
        return completo

    def regras(self):
        pasta = self.cfg["pasta"]
        try:
            with open(os.path.join(pasta, self.cfg["regras"])) as f:
                r = f.read()
            with open(os.path.join(pasta, "CONTEXTO.md")) as f:
                c = f.read()
        except OSError as e:
            raise ErroAtento(f"regras ou contexto do Grupo ilegíveis em {pasta}: {type(e).__name__}")
        return r, c

    def parado(self):
        """Há arquivo de Parada de Emergência, global ou do Grupo."""
        return est.parada_presente(est.arquivo_de_parada_global()) or est.parada_presente(est.arquivo_de_parada(self.cfg))


class Reais(Leitura):
    """As bordas do Tick: a leitura mais o Diário, a Janela e o Envio."""

    def ponto_de_partida(self):
        return self._campo(self._malote("chegadas", "--ponto-de-partida"), "proximo", "chegadas")

    def diario(self, marcador):
        d = self._malote("chegadas", "--depois", marcador, "--conversa", self.cfg["conversa_id"],
                         "--origem", "ao-vivo", "--tipo", "mensagem,edicao",
                         "--limite", str(LIMITE_PAGINA_DIARIO))
        for chave in ("chegadas", "proximo", "ultima"):
            self._campo(d, chave, "chegadas")
        return d

    def janela(self, desde_ms):
        d = self._malote("mensagens", "--conversa", self.cfg["conversa_id"], "--desde", iso(desde_ms),
                         "--ordem", "cronologica", "--limite", str(LIMITE_JANELA))
        mensagens = self._campo(d, "mensagens", "mensagens")
        if len(mensagens) >= LIMITE_JANELA:
            raise ErroAtento(f"a leitura da janela bateu no limite de {LIMITE_JANELA} mensagens; "
                             "as mais recentes não foram lidas")
        return [texto_vigente(m) for m in mensagens]

    def enviar(self, identificador, texto):
        """Pede o Envio ao malote, com o identificador que torna repetir seguro. Falha que repetir não cura
        (invocação errada, credencial recusada, uso errado da API, inclusive identificador recusado) é permanente;
        o resto, inclusive tempo esgotado, é transitório. O erro leva o código de saída, nunca a saída do malote."""
        r = self._rodar(["malote", "enviar", "--configuracao", self.cfg["configuracao_envio"],
                         "--para", self.cfg["endereco"], "--identificador", identificador, "--texto", texto],
                        TIMEOUT_MALOTE_S)
        if r.returncode in CODIGOS_PERMANENTES:
            raise ErroEnvioPermanente(f"malote enviar saiu {r.returncode}")
        if r.returncode != 0:
            raise ErroAtento(f"malote enviar saiu {r.returncode}")

    def confirmar(self, identificador):
        """Estado do Envio no malote. Saída 0 de `enviar` só diz que o pedido entrou."""
        d = self._malote("envio", "estado", identificador)
        return str(d.get("estado", "desconhecido")) if isinstance(d, dict) else "desconhecido"


class ReaisRepeticao(Leitura):
    """As bordas da repetição de um dia: a leitura mais o dia pelo intervalo de datas. Não envia, e os agentes
    descartáveis levam outro rótulo, para não se confundirem com os do Tick."""

    ROTULO = "atento-repeticao"

    def dia(self, ini_ms, fim_ms):
        """As mensagens de [ini_ms, fim_ms], cronológicas, lidas até o fim. Toda página manda a ordem: o malote muda
        o padrão dela quando há cursor. Leitura que não chega ao fim aborta."""
        mensagens, antes = [], None
        for _ in range(MAX_PAGINAS_DIA):
            args = ["mensagens", "--conversa", self.cfg["conversa_id"], "--desde", iso(ini_ms), "--ate", iso(fim_ms),
                    "--ordem", "cronologica", "--limite", str(LIMITE_PAGINA_DIA)]
            if antes:
                args += ["--antes", antes]
            d = self._malote(*args)
            mensagens += self._campo(d, "mensagens", "mensagens")
            antes = d.get("proximo")
            if not antes:
                return [texto_vigente(m) for m in mensagens]
        raise ErroAtento(f"a leitura do dia não chegou ao fim em {MAX_PAGINAS_DIA} páginas")
