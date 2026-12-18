"""O relato de uma repetição, para o terminal de quem a roda. Função pura: recebe o relato e devolve linhas.

O texto das mensagens aparece aqui (truncado como a Trilha o trunca) e só aqui: vai para o terminal, nunca para o log.
"""
import datetime


def _hora(ms, fuso):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone(datetime.timedelta(hours=fuso))).strftime("%H:%M")


def _cobertura(r, fuso):
    if not r["mensagens_lidas"]:
        return "Mensagens lidas no dia: 0"
    linha = (f"Mensagens lidas no dia: {r['mensagens_lidas']} (primeira {_hora(r['primeira_ms'], fuso)}, "
             f"última {_hora(r['ultima_ms'], fuso)})")
    if r["lacunas"]:
        linha += ". Sem mensagem por mais de 3 horas: " + ", ".join(
            f"{_hora(a, fuso)} a {_hora(b, fuso)}" for a, b in r["lacunas"])
    return linha


def _candidata(c, fuso):
    fala = "a Persona de então respondeu" if c["fala_de_entao"] else "a Persona de então não respondeu"
    saida = f"{_hora(c['hora_ms'], fuso)} {c['tipo']} -> {c['decisao']}"
    if c.get("texto"):
        saida += f" «{c['texto']}»"
    if c.get("motivo"):
        saida += f" ({c['motivo']})"
    return [f"  {saida}; {fala}", f"      «{c['mensagem']}»"]


def linhas_de_um(r, fuso, limite):
    t = r["totais"]
    linhas = [_cobertura(r, fuso),
              f"Candidatas: {t['candidatas']} (responde {t['responde']}, silêncio {t['silencio']}, "
              f"recusada {t['recusada']}, omitida {t['omitida']}, sem decisão {t['sem_decisao']}, "
              f"sem consulta {t['sem_consulta']}). Chamadas ao modelo: {t['chamadas_ao_modelo']}. "
              f"Falhas: {r['falhas']}."]
    if r["parada"]:
        linhas.append("A Parada de Emergência apareceu no meio do dia: as consultas seguintes não foram feitas.")
    linhas.append("Candidatas:")
    for c in r["candidatas"]:
        linhas += _candidata(c, fuso)
    linhas.append(f"Provocações que a Persona de então respondeu e o Gatilho não apontou: "
                  f"{len(r['perdidas_pelo_gatilho'])}")
    linhas += [f"  {_hora(p['hora_ms'], fuso)} «{p['mensagem']}»" for p in r["perdidas_pelo_gatilho"]]
    linhas.append(f"Descartadas pelas guardas: {sum(t['descartes'].values())}"
                  + (" (" + ", ".join(f"{m}: {n}" for m, n in sorted(t["descartes"].items())) + ")"
                     if t["descartes"] else ""))
    linhas += [f"  {_hora(d['hora_ms'], fuso)} {d['tipo']} ({d['motivo']}); "
               f"{'a Persona de então respondeu' if d['fala_de_entao'] else 'a Persona de então não respondeu'}"
               f"; «{d['mensagem']}»" for d in r["descartadas"]]
    if r["respostas_por_hora"]:
        linhas.append(f"Respostas por hora (Limite do Grupo: {limite}; nada foi cortado):")
        linhas += [f"  {h['hora']}h: {h['respostas']}" + (" (acima do Limite do Grupo)" if h["acima_do_limite"] else "")
                   for h in r["respostas_por_hora"]]
    return linhas


def _divergencias(d, fuso):
    linhas = []
    for titulo, chave in (("só na base", "so_na_base"), ("só na alternativa", "so_na_alternativa")):
        linhas.append(f"Candidatas {titulo}: {len(d[chave])}")
        linhas += [f"  {_hora(c['hora_ms'], fuso)} {c['tipo']} «{c['mensagem']}»" for c in d[chave]]
    linhas.append(f"Gatilhos que diferem: {len(d['gatilhos_que_diferem'])}")
    linhas += [f"  {_hora(c['hora_ms'], fuso)} base {c['base']}, alternativa {c['alternativa']} «{c['mensagem']}»"
               for c in d["gatilhos_que_diferem"]]
    linhas.append(f"Decisões que diferem: {len(d['decisoes_que_diferem'])}")
    linhas += [f"  {_hora(c['hora_ms'], fuso)} base {c['base']}, alternativa {c['alternativa']} «{c['mensagem']}»"
               for c in d["decisoes_que_diferem"]]
    return linhas


def texto(completo):
    """`completo`: {"dia", "fuso", "grupo", "limite", "configuracao", "base", "alternativa", "divergencias"}."""
    fuso, limite = completo["fuso"], completo["limite"]
    ident = ", ".join(f"{k} {v or 'ausente'}" for k, v in completo["configuracao"].items())
    linhas = [f"Repetição do dia {completo['dia']} (fuso {fuso:+g}), Grupo {completo['grupo']}. Nada foi enviado.",
              f"Configuração (início do hash): {ident}"]
    linhas.append("Diferenças em relação ao Tick:")
    linhas += [f"  - {d}" for d in completo["divergencias_do_tick"]]
    if completo["alternativa"] is not None:
        linhas.append("== Base ==")
    linhas += linhas_de_um(completo["base"], fuso, limite)
    if completo["alternativa"] is not None:
        linhas.append("== Alternativa ==")
        linhas += linhas_de_um(completo["alternativa"], fuso, limite)
        linhas.append("== Onde divergem ==")
        linhas += _divergencias(completo["divergencias"], fuso)
    return linhas
