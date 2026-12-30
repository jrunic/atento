"""Dado sintético e bordas falsas compartilhados pelos testes."""
import copy

MIN = 60000
AGORA = 1_000_000_000_000
CFG = {
    "nome": "grupo-teste", "persona_nome": "Persona", "persona_tokens": ["111"],
    "persona_autores": ["p-tel", "p-lid"], "fala_propria_por_direcao": True,
    "nome_regex": r"\bpersona\b", "continuacao_min": 5, "debounce_s": 45,
    "max_idade_min": 20, "janela_min": 60, "max_msgs": 40,
    "max_candidatas_por_lote": 3, "max_chars": 700,
    "fuso_horas": -4, "apresentacao": "Você é a Persona no grupo.",
    "endereco": "grupo@g.us", "enviar": False, "max_respostas_hora": 6,
}
ENVIA = {**CFG, "enviar": True, "configuracao_envio": "conta-x"}


def msg(i, autor, texto, antes_min, direcao="recebida", citacao=None):
    return {"id": f"m{i}", "autorId": autor, "conteudo": texto, "direcao": direcao,
            "ocorridaEm": AGORA - int(antes_min * MIN), "citacao": citacao}


def chegada(i, tipo="mensagem"):
    return {"tipo": tipo, "mensagemId": f"m{i}"}


def decisao_para(refs_texto):
    return {"respostas": [{"ref": r, "texto": t, "base": "conversa", "motivo": "x"} for r, t in refs_texto],
            "silencio": []}


class Fake:
    """Bordas falsas: guardam o que foi chamado.

    `paginas` é a lista de páginas do Diário que `diario` devolve em ordem; sem ela, uma página única
    com as `chegadas` dadas.
    """

    def __init__(self, msgs, chegadas=None, paginas=None, decisao=None, expirado_na_primeira=False):
        from atento.erros import ErroMarcadorExpirado
        self.msgs, self.decisao, self.chamadas = msgs, decisao, []
        self.paginas = list(paginas) if paginas is not None else [
            {"chegadas": chegadas if chegadas is not None else [], "proximo": "m1", "ultima": True}]
        self.expirado = expirado_na_primeira
        self._expirado_erro = ErroMarcadorExpirado
        self.gravacoes, self.registros, self.marcadores_lidos = [], [], []
        self.parada, self.sequencia_de_paradas = False, []   # a borda `parado`; a sequência vale antes da fixa
        self.parar_apos_consulta = self.parar_apos_envio = False
        self.pedidos, self.envios = [], []      # todo pedido de Envio / só os aceitos: (identificador, texto)
        self.erros_de_envio = []                # um por pedido, na ordem: exceção a levantar ou None
        self.estados_do_envio = {}              # identificador -> estado devolvido por `confirmar`
        self.total = None                       # o Limite Total entregue às Bordas (LimiteTotal), ou None
        self.erro_de_conferencia = None         # exceção que a borda `conferir` levanta
        self.ao_enviar = None                   # função chamada dentro de cada pedido de Envio
        self.preparo = None                     # o preparo dos anexos que `anexos` devolve (ou exceção); None = sem borda
        self.ao_anexos = None                   # função chamada dentro de `anexos`
        self.limpezas, self.imagens_recebidas = 0, []
        self.arquivar_resultado = None          # o que `arquivar` devolve: None/True = recolheu tudo, False = sobrou agente
        self.erro_com_imagens = None            # exceção que a consulta levanta quando leva imagens

    def bordas(self):
        from atento.tick import Bordas
        return Bordas(
            verificar=lambda: self.chamadas.append("verificar"),
            ponto_de_partida=lambda: "m0", diario=self._diario, janela=self._janela,
            nomes=lambda: {"a1": "Ana Silva"}, consultar=self._consultar,
            arquivar=self._arquivar,
            gravar=lambda e: self.gravacoes.append(copy.deepcopy(e)),
            regras=lambda: ("REGRAS", "CONTEXTO"), registrar=self.registros.append,
            enviar=self._enviar, confirmar=self._confirmar, parado=self._parado,
            conferir=self._conferir, total=self.total,
            anexos=self._anexos if self.preparo is not None else None, limpar_anexos=self._limpar)

    def _conferir(self):
        self.chamadas.append("conferir")
        if self.erro_de_conferencia:
            raise self.erro_de_conferencia

    def _parado(self):
        self.chamadas.append("parado")
        if self.sequencia_de_paradas:
            return self.sequencia_de_paradas.pop(0)
        return self.parada

    def _enviar(self, identificador, texto):
        self.pedidos.append((identificador, texto))
        if self.ao_enviar:
            self.ao_enviar()
        erro = self.erros_de_envio.pop(0) if self.erros_de_envio else None
        if erro:
            raise erro
        self.envios.append((identificador, texto))
        if self.parar_apos_envio:
            self.parada = True

    def _confirmar(self, identificador):
        self.chamadas.append(("confirmar", identificador))
        return self.estados_do_envio.get(identificador, "enviado")

    def _diario(self, marcador):
        self.marcadores_lidos.append(marcador)
        if self.expirado:
            self.expirado = False
            raise self._expirado_erro("marcador expirado")
        pagina = self.paginas.pop(0) if len(self.paginas) > 1 else self.paginas[0]
        return pagina

    def _janela(self, desde_ms):
        self.chamadas.append(("janela", desde_ms))
        return self.msgs

    def _anexos(self, plano, msgs):
        self.chamadas.append(("anexos", len(self.gravacoes)))
        if self.ao_anexos:
            self.ao_anexos()
        if isinstance(self.preparo, Exception):
            raise self.preparo
        return self.preparo

    def _arquivar(self):
        self.chamadas.append("arquivar")
        if isinstance(self.arquivar_resultado, Exception):
            raise self.arquivar_resultado
        return self.arquivar_resultado

    def _limpar(self, manter_marca=False):
        self.limpezas += 1
        self.marcas_mantidas = getattr(self, "marcas_mantidas", []) + [manter_marca]
        self.chamadas.append("limpar")

    def _consultar(self, pedido, esquema, imagens=()):
        self.chamadas.append(("consultar", pedido, esquema))
        self.imagens_recebidas.append(list(imagens))
        if imagens and self.erro_com_imagens:
            raise self.erro_com_imagens
        if self.parar_apos_consulta:
            self.parada = True
        if isinstance(self.decisao, Exception):
            raise self.decisao
        return self.decisao

    def consultas(self):
        return [c for c in self.chamadas if isinstance(c, tuple) and c[0] == "consultar"]

    def janelas(self):
        return [c for c in self.chamadas if isinstance(c, tuple) and c[0] == "janela"]

    def eventos(self, nome):
        return [r for r in self.registros if r.get("evento") == nome]
