"""Núcleo do envio: identificador, Limite do Grupo, ordem das guardas e retenção. Funções puras, sem I/O."""
import uuid

UMA_HORA_MS = 3600000
UM_DIA_MS = 24 * UMA_HORA_MS


def identificador_de_envio(cfg, mensagem_id):
    """UUID derivado do endereço do Grupo e da mensagem provocadora: repetir o pedido não duplica.
    Não usa o nome da configuração, para renomear o Grupo não mudar os identificadores."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"atento/{cfg['endereco']}/{mensagem_id}"))


def envios_da_ultima_hora(estado, agora_ms):
    return [t for t in estado.get("envios_hora", []) if agora_ms - t < UMA_HORA_MS]


def vagas(cfg, estado, agora_ms):
    """Quantas Respostas ainda cabem no Limite do Grupo: o teto, menos os Envios da última hora, menos as
    Respostas decididas que ainda esperam o pedido (elas já ocupam uma vaga)."""
    usados = len(envios_da_ultima_hora(estado, agora_ms)) + len(estado.get("decididas", {}))
    return max(0, cfg["max_respostas_hora"] - usados)


def decidir_envio(cfg, estado, mensagem_id, agora_ms, parado, total_cheio=False):
    """O que fazer com uma Resposta decidida, antes do pedido. A ordem é fixa: já pedida pula (e nunca conta no
    Limite); a Parada vence o Limite; o Limite do Grupo vem antes do Limite Total; só então envia. Devolve "pular",
    "parar", "limite", "limite_total" ou "enviar"."""
    if identificador_de_envio(cfg, mensagem_id) in estado.get("enviados", {}):
        return "pular"
    if parado:
        return "parar"
    if len(envios_da_ultima_hora(estado, agora_ms)) >= cfg["max_respostas_hora"]:
        return "limite"
    if total_cheio:
        return "limite_total"
    return "enviar"


def podar(estado, agora_ms):
    """Tira do estado o que passou da retenção: os Envios da hora (1 h), os identificadores já pedidos e as
    mensagens respondidas (24 h). Respostas decididas e a confirmar não se podam aqui."""
    estado["envios_hora"] = envios_da_ultima_hora(estado, agora_ms)
    for chave in ("enviados", "respondidas"):
        if chave in estado:
            estado[chave] = {k: v for k, v in estado[chave].items()
                             if agora_ms - (v if isinstance(v, int) else v["em_ms"]) < UM_DIA_MS}
