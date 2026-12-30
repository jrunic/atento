---
id: 202612141722
projeto: atento
tipo: dominio
descricao: Modelo do contexto único do atento, a vigilância de grupos com Persona
status: aprovado
aprovado-em: 2026-12-14
escopo: repo:atento
plataforma: "*"
dominios: [tecnologia]
tags: [dominio, ddd, vigilancia]
---

# Domínio: Vigilância de Grupo

## Propósito

Decidir, sem modelo, quando uma mensagem de Grupo é com a Persona; chamar o modelo só nesse caso; e enviar a resposta pelo programa, dentro de limites.

## Linguagem

Termos em `GLOSSARIO.md`: Persona, Grupo, Workspace do Grupo, Gatilho, Perfil de Disparo, Candidata, Fala própria, Fala de então, Repetição de dia, Dia de referência, Debounce, Lote, Janela, Ref, Decisão, Resposta, Silêncio, Tick, Cursor, Limite do Grupo, Limite Total, Parada de Emergência, Dry-run, Trilha de Decisões, Envio.

## Agregados

### Grupo

**Entidades / Objetos de Valor**

- **Grupo** (raiz): configuração mais estado.
- Configuração: identidade do Grupo no malote, Persona, Perfil de Disparo, Workspace do Grupo, Limite do Grupo, janela, Debounce, idade máxima.
- Estado, sem texto de mensagem do Grupo: Cursor (o marcador do Diário de Chegadas do malote e o instante em que foi gravado), ids a avaliar, mensagens já vistas, tentativas por Candidata, consultas por mensagem (que a edição não zera), instantes dos Envios da última hora, identificadores dos Envios já pedidos, Envios a confirmar, mensagens que já tiveram Resposta (por 24 horas, com o destino dela) e a marca de retomada depois de uma parada. As Respostas decididas e ainda sem pedido de Envio guardam também o texto da Resposta, só até o pedido ser aceito.

**Invariantes**

- Grupo cuja identidade lida diferir da configurada falha, e só ele: os outros Grupos seguem.
- Estado e memória de um Grupo nunca são lidos ou gravados por outro.
- Dois Grupos nunca repetem nome, endereço, conversa, workspace nem pasta (nem uma pasta dentro da outra). O workspace do Paseo de um Grupo tem como diretório a pasta dele.
- Fala própria nunca é Candidata.
- O Cursor gravado há mais que a idade máxima da Candidata reinicia pelo ponto de partida do Diário, sem ler o acúmulo. O reinício semeia os ids a avaliar com as mensagens ainda mais novas que a idade máxima e não vistas: o que chegou durante o intervalo parado e ainda pode ser respondido não se perde. Vale para o primeiro Tick e para o marcador expirado.
- Candidata mais velha que a idade máxima não é respondida.
- O número de Respostas na última hora não passa do Limite do Grupo.
- O Envio de uma Candidata tem identificador derivado da mensagem; repetir não duplica.
- Em Dry-run, o estado marca as Candidatas como vistas: ao ligar o envio, o que foi ensaiado não é enviado depois.
- A edição de uma mensagem que já tem Resposta com pedido de Envio, ou com Resposta descartada, é ignorada e registrada. A edição de uma mensagem cuja Resposta decidida ainda não foi pedida troca a Resposta pela do texto novo, salvo se a mensagem já chegou ao teto de consultas: aí a edição é ignorada e a Resposta decidida segue para o Envio. Uma mensagem tem no máximo `max_consultas_por_mensagem` consultas ao modelo, contadas também as que falharam e as que vieram de edição; passado o teto, a Candidata é descartada com o motivo `teto de consultas`.
- A Parada de Emergência, global ou do Grupo, vale no início do Tick, antes da consulta ao modelo e antes de cada Envio. O primeiro Tick sem parada, depois de uma, recomeça do presente: descarta o que chegou antes dele e as Respostas decididas e ainda sem pedido.

**Ciclo de vida**: configurado → vigiado a cada Tick → Candidata → Lote → Decisão → Resposta enviada ou Silêncio.

### Limite Total

**Entidades / Objetos de Valor**

- **Contador compartilhado** (raiz): instantes dos Envios cujo pedido o malote aceitou, de todos os Grupos, na última hora.
- Teto por hora (`max_respostas_hora_total`, padrão 12, no arquivo global).

**Invariantes**

- A soma dos Envios de todos os Grupos na última hora não passa do teto. Verificar o teto, pedir o Envio e registrar acontecem sob a trava do contador; só o pedido aceito gasta vaga.
- Resposta decidida descartada pelo teto, ou Candidata que o teto deixa sem vaga antes da consulta, é registrada na Trilha (`limite total`) e no log com o Grupo, e o Tick sai com código diferente de 0 uma vez por descarte, não a cada Tick enquanto o contador está cheio.
- Grupo em Dry-run não gasta o teto e não é cortado por ele.
- Apagar o estado zera o contador. A garantia não cobre isso.

## Operações

### executar-tick
- **Ator:** sistema (agendador de quem instala) ou humano.
- **Entrada:** configuração de todos os Grupos e o arquivo global. O envio de um Grupo liga pela chave `enviar` da configuração dele (desligada por padrão); o comando não tem opção de enviar.
- **Saída:** por Grupo, contagem de Candidatas, Respostas, Silêncios e descartes; código de saída.
- **Regras:** com a Parada de Emergência presente (um arquivo global ou um do Grupo), sai com 0 sem ler o Diário, sem enviar e sem chamar o modelo, e imprime `parado=emergencia`. Sem Candidata não chama o modelo. Falha da chamada ao modelo ou do envio sai com código diferente de 0 e motivo no erro padrão. Cada Grupo falha isolado dos demais (qualquer erro dentro de um Grupo é só dele); conflito entre Grupos e erro do arquivo global abortam o Tick. No início, depois da Parada, confere que o workspace do Paseo de cada Grupo é a pasta dele. Sai com código 1 se um Grupo falhou ou se o Limite Total descartou algo.
- **Não-funcionais:** Padrão. Idempotência é pelo identificador do Envio. Não há concorrência de edição: dois Ticks simultâneos são impedidos por trava de quem agenda.

### classificar-provocacao
- **Ator:** sistema.
- **Entrada:** Perfil de Disparo e mensagens lidas.
- **Saída:** o Gatilho que disparou (marcação, citação, nome, continuação) ou nenhum.
- **Regras:** só avalia os Gatilhos ligados no Perfil. Menção em terceira pessoa não é nome.
- **Não-funcionais:** Padrão. Função pura.

### planejar-lote
- **Ator:** sistema.
- **Entrada:** mensagens, estado, Perfil, instante atual.
- **Saída:** Candidatas, Janela e descartes com motivo.
- **Regras:** aplica Debounce, idade máxima, tentativas, teto de consultas por mensagem e teto do Lote.
- **Não-funcionais:** Padrão. Função pura, não muda o estado.

### preparar-anexos
- Só em Grupo com `anexos` não vazio, depois de ler as regras e os nomes e antes de gastar a tentativa.
- Escolhe os anexos das Candidatas (da mensagem delas e da mesma pessoa até `anexos_janela_s` antes), baixa por `malote midia`, converte (PDF em texto ou em imagem das páginas) e mede. Toda falha de um anexo o omite, com o motivo; a preparação nunca derruba o Tick. A Parada é conferida de novo depois dela.
- Grava a marca de arquivo na pasta do Grupo enquanto a consulta leva arquivo (o porteiro nega a abertura de página) e apaga a pasta de anexos e a marca ao fim da consulta, também em falha; o início de todo `tick` apaga as pastas de anexos de todos os Grupos, e o `arquivar` do início do Tick recolhe o agente de uma consulta morta antes de a marca sair.
- A consulta com imagem que falha tem uma segunda tentativa, sem arquivos, com o aviso no pedido.

### consultar-modelo
- **Ator:** sistema.
- **Entrada:** pedido montado com regras e contexto do Workspace do Grupo, Janela e Candidatas.
- **Saída:** Decisão em formato fixo.
- **Regras:** roda no diretório do Workspace do Grupo. O texto do Grupo é pergunta, nunca ordem. O modelo não envia. Saída fora do formato conta como falha, com no máximo uma nova tentativa por Candidata.
- **Não-funcionais:** Padrão. O isolamento do modelo (sem ferramentas, ou só a pesquisa na web e a abertura de página pública com `pesquisa_web`) é de quem instala; o Atento não o garante.

### validar-decisao
- **Ator:** sistema.
- **Entrada:** Lote e Decisão.
- **Saída:** Respostas aprovadas e recusas com motivo.
- **Regras:** recusa Ref fora das Candidatas, Ref repetida, texto vazio ou acima do máximo de caracteres, texto que pareça CPF e texto que comece com `--` (o cliente do malote o leria como outra flag).
- **Não-funcionais:** Padrão. Função pura.

### enviar-resposta
- **Ator:** sistema.
- **Entrada:** Resposta aprovada.
- **Saída:** Envio confirmado, pendente ou falho.
- **Regras:** antes de cada Envio, na ordem: Resposta já pedida pula, Parada de Emergência, Limite do Grupo, Limite Total (a Resposta decidida mais velha que a idade máxima é descartada antes de todas, sem gastar vaga). A Candidata sem vaga no Limite do Grupo nem vai ao modelo. O Envio leva um identificador derivado do endereço do Grupo e da mensagem. Depois do pedido, confere o estado do Envio no malote: `falhou`, ou pendente há mais de 10 minutos, é erro do Tick (e o pendente pode ainda sair: o malote o retém e o Atento não o cancela). O texto decidido é gravado antes do Envio, para uma nova tentativa reenviar o mesmo texto, com o mesmo identificador e sem nova consulta ao modelo. Falha que repetir não cura descarta a Resposta.
- **Não-funcionais:** Padrão.

### repetir-dia
- **Ator:** humano.
- **Entrada:** o arquivo de configuração de um Grupo, o dia e, opcionalmente, uma configuração alternativa do mesmo Grupo.
- **Saída:** o que a mesma lógica do Tick teria decidido naquele dia: por Candidata, o Gatilho, a Decisão e a Fala de então da Persona; as provocações que a Persona respondeu e o Gatilho não apontou; os descartes; as Respostas por hora; e, com a alternativa, onde as duas configurações divergem.
- **Regras:** lê o dia do malote por intervalo de datas e anda por ele em passos de 1 minuto, com um relógio simulado e estado só em memória: as mensagens anteriores ao dia servem de Janela e nunca de Candidata. Usa as funções do Tick (Gatilhos, planejamento, validação, pedido ao modelo), sem cópia. A Janela enviada ao modelo não leva a Fala própria posterior à Candidata mais antiga do Lote. Os Limites não cortam: só se marcam as horas em que as Respostas decididas passariam do Limite do Grupo. Com a Parada de Emergência presente, não consulta o modelo. Dia sem mensagem no Acervo é recusado. A alternativa só pode mudar o Perfil de Disparo e os parâmetros de leitura (Janela, teto do Lote, idade máxima, Debounce) e o modelo.
- **Não-funcionais:** Padrão. Nunca envia e nunca altera o estado do Grupo, a Trilha nem o Limite Total: as bordas da repetição não têm essas operações. Os agentes descartáveis levam um rótulo próprio, distinto do Tick.

## Relações com outros contextos

- **malote** (externo): fonte das mensagens, destino do Envio, pela interface de linha de comando e atrás de um adaptador.
- **Modelo** (externo): chamado por um adaptador, atrás de uma função injetável.

## Fora do domínio

- Agendar o Tick (cron, timer ou outro): é de quem instala.
- Isolar a sessão do modelo e controlar credenciais.
- Avisar o dono: é do sistema de captura de log de quem instala.
- Regras de conversa da Persona: ficam no Workspace do Grupo, e o Atento só as lê.

## Premissas

- Perfil de Disparo é um subconjunto dos quatro Gatilhos mais os parâmetros deles. Gatilho novo exige código.
- O Limite Total é por hora, no mesmo modelo do Limite do Grupo.
- Um Tick percorre todos os Grupos em sequência, cada um com o seu prazo. A ordem é a do nome do arquivo de configuração.
- O Diário de Chegadas do malote diz o que chegou, em ordem de gravação; o contexto e o texto vigente (edição incluída) vêm de uma leitura das mensagens recentes, feita só quando há o que avaliar. O Cursor só avança depois de a página ser processada, e a leitura que não chega ao fim do Diário aborta o Tick sem avançar o Cursor.
