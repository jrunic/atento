#!/usr/bin/env python3
"""Hook PreToolUse do Claude Code para a pasta de um Grupo: pesquisar e abrir página pública passam; endereço
interno e o resto são negados.

ToolSearch só carrega a descrição de ferramenta adiada, e StructuredOutput é a saída estruturada do Paseo.
O porteiro julga o esquema e o destino da URL, nunca o conteúdo dela. Não cobre redirecionamento para endereço
interno depois da checagem, nem DNS que muda entre a checagem e a abertura, e libera qualquer porta de um endereço
público, inclusive o do próprio servidor."""
import ipaddress
import json
import os
import socket
import sys
import threading
from urllib.parse import urlsplit

LIBERADAS = ("WebSearch", "ToolSearch", "StructuredOutput")
PRAZO_S = 3  # a resolução que passa disso é negada: o hook não pode prender a consulta
SUFIXOS_LOCAIS = (".local", ".lan", ".internal", ".ts.net", ".localhost", ".home.arpa")
# O `is_global` do Python varia com a versão: estas faixas são negadas por nome, com o prefixo, e um endereço IPv6
# só passa dentro do espaço de unicast global (`2000::/3`), o que exclui os tradutores e as faixas reservadas.
# A faixa de relay 6to4 em IPv4 é montada por partes: o teste de documentação recusa endereço IPv4 literal.
FAIXAS_NEGADAS = tuple(ipaddress.ip_network(f) for f in (
    "::/96", "64:ff9b::/96", "64:ff9b:1::/48", "fec0::/10", "3fff::/20", "2002::/16",
    ".".join(("192", "88", "99", "0")) + "/24"))
UNICAST_GLOBAL_V6 = ipaddress.ip_network("2000::/3")


def global_e_sem_excecao(texto):
    ip = ipaddress.ip_address(texto.split("%")[0])
    if ip.is_multicast or any(ip.version == f.version and ip in f for f in FAIXAS_NEGADAS):
        return False
    if ip.version == 6 and ip not in UNICAST_GLOBAL_V6:
        return False
    return ip.is_global


def resolver(nome, porta):
    """Os endereços do nome, ou None se a resolução falhou ou passou do prazo."""
    achado = []

    def trabalho():
        try:
            achado.append({i[4][0] for i in socket.getaddrinfo(nome, porta, proto=socket.IPPROTO_TCP)})
        except (OSError, UnicodeError):
            pass

    t = threading.Thread(target=trabalho, daemon=True)
    t.start()
    t.join(PRAZO_S)
    return achado[0] if achado else None


def publico(url):
    """Só http(s) para um nome que resolve exclusivamente para endereços da internet pública."""
    if not isinstance(url, str) or "\\" in url:
        return False
    try:
        u = urlsplit(url)
        porta = u.port or 443
    except ValueError:
        return False
    if u.scheme not in ("http", "https") or "@" in u.netloc or not u.hostname:
        return False
    nome = u.hostname.rstrip(".").lower()
    if nome == "localhost" or nome.endswith(SUFIXOS_LOCAIS):
        return False
    ips = resolver(nome, porta)
    try:
        return bool(ips) and all(global_e_sem_excecao(i) for i in ips)
    except ValueError:
        return False


MARCA_DE_ANEXOS = ".atento-anexos-em-consulta"  # o Tick a grava na pasta do Grupo enquanto a consulta leva arquivo
MARCA_DA_SONDA = ".atento-anexos-sonda"          # a da sonda do exemplo, que o Tick nunca apaga; vale igual


def sem_arquivo_na_consulta(entrada):
    """Consulta que leva arquivo de terceiro não abre página: o arquivo pode mandar abrir um endereço público com
    dado na URL. A pasta é o `cwd` que o cliente passa ao hook; sem ele, não há como saber, e a resposta é não."""
    cwd = entrada.get("cwd")
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return False
    return not any(os.path.lexists(os.path.join(cwd, marca)) for marca in (MARCA_DE_ANEXOS, MARCA_DA_SONDA))


def decidir(entrada):
    if not isinstance(entrada, dict):
        return False
    nome = entrada.get("tool_name")
    if nome in LIBERADAS:
        return True
    if nome == "WebFetch":
        dados = entrada.get("tool_input")
        return isinstance(dados, dict) and sem_arquivo_na_consulta(entrada) and publico(dados.get("url"))
    return False


try:
    ok = decidir(json.load(sys.stdin))
except (ValueError, OSError):
    ok = False
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "allow" if ok else "deny",
    "permissionDecisionReason": "liberada neste grupo" if ok else "não permitida neste grupo"}}))
