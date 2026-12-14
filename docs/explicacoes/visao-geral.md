---
id: 202612141658
projeto: atento
tipo: explicacao
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: O quê e para quem em 30 segundos, visão geral do atento.
tags: [explicacao, visao-geral, python]
---

# atento: o quê e para quem

O Atento vigia grupos de WhatsApp e só aciona um modelo de IA quando a mensagem é com ele. Assim o modelo não roda a cada mensagem, e quem responde no grupo é o programa, dentro de limites por grupo e no total.

## Para quem

Quem mantém um assistente em grupos de WhatsApp e quer que ele responda só quando for chamado, sem custo contínuo de modelo e sem risco de o modelo mandar mensagem por conta própria.

## O que faz

- Lê as mensagens que chegam pelo malote.
- Decide, por regra determinística, se a mensagem é com o assistente.
- Só então chama o modelo, numa sessão isolada por grupo.
- Envia a resposta pelo malote, respeitando os limites.
