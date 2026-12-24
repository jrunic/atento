#!/usr/bin/env python3
"""Hook PreToolUse do Claude Code para a pasta de um Grupo: só a pesquisa na web passa; o resto é negado.

ToolSearch só carrega a descrição de ferramenta adiada, e StructuredOutput é a saída estruturada do Paseo."""
import json
import sys

LIBERADAS = ("WebSearch", "ToolSearch", "StructuredOutput")

try:
    nome = json.load(sys.stdin).get("tool_name")
except (ValueError, AttributeError):
    nome = None
ok = nome in LIBERADAS
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "allow" if ok else "deny",
    "permissionDecisionReason": "liberada neste grupo" if ok else "ferramenta não permitida neste grupo"}}))
