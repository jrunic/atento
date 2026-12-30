---
id: 202612141720
projeto: atento
tipo: referencia
descricao: "Linguagem universal do atento: termos da vigilância de grupos, com sinônimos a evitar"
status: aprovado
aprovado-em: 2026-12-14
escopo: repo:atento
plataforma: "*"
tags: [glossario, atento, linguagem-universal, ddd]
---

# Atento

Vigia grupos de WhatsApp e só aciona um modelo quando a mensagem é com a Persona. Este glossário fixa os termos do núcleo. Nenhum deles nomeia um grupo, uma pessoa ou um cliente.

## Vocabulário

### Quem e onde

**Persona**:
O assistente que responde no Grupo. Tem nome, uma identidade no Acervo e regras próprias. O programa fala em nome dela; o modelo nunca fala.
*Evitar*: bot, agente (agente é o do Workspace), assistente.

**Grupo**:
Uma conversa de grupo vigiada. Tem configuração, estado e Workspace próprios, e nada dele aparece em outro Grupo.
*Evitar*: chat, sala, conversa (conversa é do malote).

**Workspace do Grupo**:
A pasta onde o modelo é chamado para aquele Grupo, com `CONTEXTO.md`, regras e memória próprios, e o workspace do Paseo cujo diretório é essa pasta. É o que impede a contaminação entre Grupos. O Atento confere que pasta e workspace não se repetem entre Grupos e que o workspace é a pasta; não reconhece uma pasta de projeto real.
*Evitar*: pasta do grupo, sessão.

### O que dispara

**Gatilho**:
Uma regra determinística que diz se uma mensagem é com a Persona. Os quatro: marcação, citação, nome e continuação.
*Evitar*: trigger, regra de disparo, filtro.

**Perfil de Disparo**:
O conjunto de Gatilhos ligados para um Grupo, com os parâmetros deles (por exemplo, a expressão do nome e os minutos de continuação). O código é o mesmo para todos os Grupos; o Perfil é o que muda.
*Evitar*: modo, preset, versão.

**Candidata**:
Mensagem que um Gatilho aponta como provocação à Persona e que passou nas guardas (idade, tentativas, teto do Lote).
*Evitar*: provocação (é o fato; Candidata é o que o plano separou), pendente.

**Fala própria**:
Mensagem da própria Persona no Acervo lido. Nunca é Candidata.
*Evitar*: mensagem do bot, resposta anterior.

**Debounce**:
Espera mínima antes de avaliar uma mensagem, para o autor terminar de escrever.
*Evitar*: atraso, delay.

### O que vai ao modelo

**Lote**:
As Candidatas entregues ao modelo numa única chamada. Tem teto por chamada.
*Evitar*: batch, rodada (rodada é do roadmap).

**Janela**:
As mensagens recentes que acompanham o Lote como contexto.
*Evitar*: histórico, contexto (contexto é o `CONTEXTO.md` do Workspace).

**Ref**:
O número de uma mensagem dentro da Janela, que o modelo usa para dizer a qual Candidata responde.
*Evitar*: id (o id é da mensagem no malote), índice.

**Decisão**:
O que o modelo devolve para um Lote: Respostas e Silêncios, em formato fixo. É proposta, não ordem.
*Evitar*: saída do modelo, resposta do modelo.

**Resposta**:
Texto que a Persona enviaria a uma Candidata, proposto pelo modelo e aprovado pela validação.
*Evitar*: mensagem, reply.

**Silêncio**:
Decisão de não responder a uma Candidata, com motivo.
*Evitar*: ignorar, descarte (descarte é pelas guardas, antes do modelo).

### Ritmo e limites

**Tick**:
Uma execução do Atento: lê, planeja, consulta o modelo se houver Candidata, valida e envia. Percorre todos os Grupos configurados.
*Evitar*: ciclo (ciclo é do roadmap), execução, rodada.

**Cursor**:
O ponto do Diário de Chegadas do malote até onde um Grupo já foi lido: um marcador, com o instante em que foi gravado. Cursor gravado há mais que a idade máxima da Candidata reinicia pelo ponto de partida do Diário, e o que chegou no intervalo e ainda é mais novo que a idade máxima é avaliado.
*Evitar*: checkpoint, offset.

**Limite do Grupo**:
O máximo de Respostas por hora de um Grupo (chave `max_respostas_hora`). A Candidata além das vagas nem vai ao modelo.
*Evitar*: cota, rate limit.

**Limite Total**:
O máximo de Envios por hora somando todos os Grupos que enviam (chave `max_respostas_hora_total` do arquivo global, padrão 12). Contador compartilhado, com trava. Ao descartar uma Resposta ou uma Candidata por causa dele, o Tick registra no log e sai com código diferente de 0.
*Evitar*: limite global, teto geral.

**Parada de Emergência**:
Arquivo que, presente, faz o Tick sair sem ler o malote, sem enviar e sem chamar o modelo. Há um global, que para todos os Grupos, e um por Grupo. Vale no início do Tick, antes da consulta ao modelo e antes de cada Envio. Ao religar, o Atento recomeça do presente.
*Evitar*: kill switch, pausa.

**Trava de execução**:
O que impede dois Ticks de rodarem ao mesmo tempo e põe um teto no tempo de um Tick preso. É de quem agenda o Tick (o `flock` do cron, o timer do systemd, o castor), não do Atento.
*Evitar*: lock, mutex, "a trava" sem qualificar.

**Trava do modelo**:
O que nega ao modelo tudo o que não é pesquisar na web e abrir página pública, na sessão do Workspace do Grupo. É do cliente do agente (permissões e hook da pasta do Grupo), não do Atento, e vale só para o cliente em que foi medida.
*Evitar*: sandbox, isolamento (isolamento é o conjunto do que o Atento não garante), "a trava" sem qualificar.

**Anexo entregue**:
A imagem, ou o texto ou as páginas de um PDF, que o programa baixou, converteu e pôs no pedido de uma consulta, num Grupo com `anexos` ligado. O pedido diz de qual mensagem veio e para qual Candidata vale; o que não pôde ser entregue vem com o motivo. É dado de terceiro, nunca ordem.
*Evitar*: mídia (é o que o malote guarda), upload.

**Dry-run**:
Modo padrão: decide e registra o que enviaria, mas não envia. Enviar é opt-in.
*Evitar*: simulação, teste.

### Medir sem enviar

**Repetição de dia**:
Rodar a lógica do Tick sobre as mensagens de um dia passado do Grupo, com relógio simulado, para ver o que o Atento teria decidido. Nunca envia e não altera o que o Grupo guarda.
*Evitar*: simulação, replay, reprocesso (reprocesso é do malote).

**Dia de referência**:
O dia que o dono escolhe como régua para medir mudança de Perfil, repetido com a configuração congelada (o arquivo do Grupo, as regras e o contexto, com hash), para comparar um Perfil com outro.
*Evitar*: dia de teste, baseline.

**Fala de então**:
A Fala própria da Persona até 2 minutos depois de uma mensagem, no dia repetido: o que ela fez na época. Não é Resposta: Resposta é só o texto que o modelo propõe.
*Evitar*: resposta histórica, resposta de então.

### Registro

**Trilha de Decisões**:
O registro, só do usuário e fora do log do job, do que a Persona teria respondido e do que calou, para conferir o dry-run.
*Evitar*: log de decisões, histórico.

**Resposta decidida**:
Resposta aprovada pela validação cujo pedido de Envio ainda não foi aceito pelo malote. O texto fica guardado no estado, só até o pedido ser aceito ou a Resposta ser descartada.
*Evitar*: fila, rascunho.

**Menção desconhecida**:
Menção `@número` numa mensagem avaliada cujo número não está em `persona_tokens`. A Trilha registra o evento, porque com `persona_tokens` errado a Persona fica muda sem aviso.
*Evitar*: menção inválida.

**Envio**:
O pedido de envio ao malote, com identificador derivado da mensagem provocadora, de modo que repetir o pedido não duplica a mensagem.
*Evitar*: postagem, disparo.

## Relações

- Um **Grupo** tem um **Perfil de Disparo**, um **Workspace do Grupo**, um **Cursor** e um **Limite do Grupo**.
- Um **Tick** percorre N **Grupos**, respeita um **Limite Total** e roda sob uma **Trava de execução**.
- Um **Workspace do Grupo** roda o modelo sob a **Trava do modelo**.
- Um **Lote** tem de uma a N **Candidatas** (N é o teto do Lote) e uma **Janela**.
- Uma **Decisão** tem **Respostas** e **Silêncios**, cada um ligado a uma **Candidata** pela **Ref**.

## Diálogo de exemplo

> Dev: Se a mensagem cita uma fala da Persona, vira Candidata?
> Especialista: Se o Perfil de Disparo do Grupo liga a citação, sim, e só depois de passar no Debounce e na idade máxima.
> Dev: E se o Limite do Grupo já estourou?
> Especialista: A Candidata segue ao modelo só se couber; a Resposta que passar do Limite é descartada com motivo.

## Ambiguidades resolvidas

- **"Provocação" × "Candidata":** provocação é o fato de uma mensagem acionar um Gatilho; Candidata é a provocação que passou nas guardas e foi ao Lote.
- **"Ciclo", "rodada" e "tick":** Tick é a execução do programa; ciclo e rodada são do roadmap de desenvolvimento e não aparecem no código.
- **"Agente":** o agente do Workspace é quem o modelo executa; a Persona é a identidade que o Grupo enxerga.
