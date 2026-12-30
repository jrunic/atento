---
id: 202612141900
projeto: atento
tipo: referencia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Chaves do arquivo de configuração de um Grupo do atento, com padrão e efeito de cada uma
tags: [referencia, configuracao]
---

# Configuração de um Grupo

Um arquivo TOML por Grupo, no diretório de configuração. O `tick` percorre todos os Grupos do diretório, um por vez, na ordem alfabética do nome do arquivo, e o erro de um Grupo não impede os outros. Um arquivo opcional, `atento.toml`, guarda o Limite Total (seção abaixo) e não é um Grupo. Um exemplo completo, com valores sintéticos, está em `exemplos/`: `grupo.toml`, `segundo-grupo.toml` e `atento.toml` formam um diretório de configuração válido.

## Onde ficam os arquivos

| O quê | Onde |
|---|---|
| Configuração | `$XDG_CONFIG_HOME/atento/`, ou `~/.config/atento/` |
| Estado e Trilha de Decisões | `$XDG_STATE_HOME/atento/<nome>/`, ou `~/.local/state/atento/<nome>/` |
| Os dois, juntos | `$ATENTO_HOME/configuracao/` e `$ATENTO_HOME/estado/<nome>/`, quando `ATENTO_HOME` está definida |

Chave que o Atento não conhece (por exemplo `gatilho`, escrita errada) aborta o Grupo, com o nome da chave no erro.

O estado guarda só ids, nunca o texto das mensagens do Grupo. Com o envio ligado, guarda também o texto da Resposta decidida, só até o pedido de Envio ser aceito. A Trilha guarda o texto da Resposta proposta e a pergunta, é só do usuário (permissão 0600) e fica fora do log.

## Chaves obrigatórias

| Chave | O que é |
|---|---|
| `nome` | Nome do Grupo. Dá nome à pasta de estado e ao rótulo dos agentes. Texto não vazio, sem `/` nem `\`, sem ponto no início e diferente de `PARAR`. |
| `conversa_id` | Identificador da conversa no malote. |
| `endereco` | Endereço do Grupo. Se a conversa lida tiver outro, o Tick aborta. |
| `persona_nome` | Nome da Persona, usado no pedido ao modelo. |
| `persona_tokens` | Números que, depois de `@`, marcam a Persona. O número que o WhatsApp escreve numa menção pode ser o telefone ou um identificador de conta de 15 dígitos, e pode não ser o que você espera: copie de uma menção real à Persona no próprio grupo. Menção com número que não está aqui não provoca a Persona, e o Tick não avisa. |
| `persona_autores` | Identificadores de autor que são a Persona. |
| `nome_regex` | Expressão que reconhece o nome da Persona numa mensagem. Só é exigida (e conferida) com o Gatilho `nome` ligado. |
| `apresentacao` | Primeira frase do pedido ao modelo. |
| `fuso_horas` | Diferença para UTC, usada nas horas do pedido (por exemplo, `-3`). |
| `workspace` | Identificador do workspace do Paseo onde o modelo roda. O diretório dele tem de ser a `pasta` do Grupo: o Tick confere no início, uma vez para todos os Grupos, e o Grupo que não confere falha sem chamar o malote nem o modelo. |
| `pasta` | Pasta com `CONTEXTO.md` e o arquivo de regras da Persona, e só desse Grupo. Dois Grupos não podem ter a mesma pasta nem uma dentro da outra. O Atento não reconhece que uma pasta é a de um projeto real: aponte para uma pasta feita para o Grupo. |
| `regras` | Nome do arquivo de regras dentro de `pasta`. |
| `provider` | Provider do Paseo. |
| `modelo` | Modelo. Sem ele o provider usa o padrão dele, que costuma ser o mais barato. |

## Chaves com padrão

| Chave | Padrão | O que faz |
|---|---|---|
| `gatilhos` | os quatro | Perfil de Disparo: a lista dos Gatilhos que valem neste Grupo, entre `marcacao`, `citacao`, `nome` e `continuacao`. Lista vazia, valor desconhecido ou repetido aborta o Grupo. |
| `fala_propria_por_direcao` | `true` | Mensagem enviada pela conta lida é fala da Persona. |
| `continuacao_min` | 5 | Minutos em que uma pergunta logo depois de uma fala da Persona vale como continuação. |
| `debounce_s` | 45 | Segundos que uma mensagem espera antes de ser avaliada. |
| `max_idade_min` | 20 | Mensagem mais velha que isso não é respondida. |
| `janela_min` | 60 | Minutos de conversa que acompanham o pedido como contexto. |
| `max_msgs` | 40 | Mensagens da Janela. |
| `max_candidatas_por_lote` | 3 | Candidatas por chamada ao modelo. |
| `max_consultas_por_mensagem` | 3 | De 1 a 20. Consultas ao modelo por mensagem, contadas as que falharam e as que vieram de edição de texto. Passado o teto, a Candidata é descartada (`teto de consultas`) e a edição não reabre a avaliação. Sem teto, uma mensagem editada a cada Tick poderia gerar cerca de 10 consultas dentro da idade máxima. |
| `anexos` | `[]` | Lista dos tipos de anexo que a Persona vê: `"imagem"`, `"pdf"` (sem repetição). Vazia desliga tudo, e as chaves abaixo só são conferidas entre si com a lista não vazia. `"pdf"` exige `pdfinfo`, `pdftotext` e `pdftoppm` (poppler) no PATH. Com `anexos`, `prazo_total_s` tem de passar `espera_do_modelo_s` mais 30 s de reserva (15 s de folga da chamada e 15 s para arquivar e enviar) em pelo menos `anexo_conversao_s`: com 75 s de espera do modelo e 105 s de prazo sobram 0 s, e a configuração é recusada. |
| `max_anexos` | 3 | De 1 a 5. Anexos entregues por consulta; cada página de PDF em imagem conta um. |
| `anexo_max_bytes` | 5242880 | De 1024 a 52428800. Tamanho máximo do arquivo; acima, o anexo é omitido (confere antes de baixar). |
| `anexo_max_pixels` | 25000000 | De 1000000 a 50000000. Pixels máximos de uma imagem; o Paseo recusa a consulta inteira acima de 50 milhões. |
| `max_paginas` | 3 | De 1 a 5. Páginas lidas de um PDF; as outras são cortadas e o pedido diz "páginas 1 a N de M". |
| `anexo_max_caracteres` | 8000 | De 100 a 30000. Texto extraído de um PDF, por anexo; o que passa é cortado, com aviso no pedido. |
| `anexo_max_caracteres_total` | 20000 | De 100 a 30000 (o pedido vai como argumento de linha de comando, que o sistema limita a cerca de 128 KiB). O mesmo, somando os anexos da consulta. |
| `anexo_conversao_s` | 10 | De 1 a 60. Tempo máximo de cada conversão (`pdfinfo`, `pdftotext`, `pdftoppm`); estourou, o anexo é omitido. Não pode passar de `anexo_orcamento_s`. |
| `anexo_orcamento_s` | 30 | De 1 a 90, e menor que `prazo_total_s`. Tempo total que a preparação dos anexos pode gastar no Tick; o resto é omitido. |
| `anexo_espera_s` | 90 | De 0 a 120, e menor que `max_idade_min` em segundos. Quanto a Candidata espera, contado da mensagem do anexo, por um anexo (dela ou de uma imagem anterior da mesma pessoa) que o malote ainda não baixou; passado o prazo, ela segue sem o anexo e o pedido diz que não chegou. Fica acima de `debounce_s` (45 s por padrão): o Debounce já espera isso, e um prazo menor nunca seguraria nada. |
| `anexos_janela_s` | 300 | De 30 a 3600, e no máximo `janela_min` vezes 60. Quanto antes da Candidata um anexo da mesma pessoa ainda vale. |
| `max_chars` | 700 | Tamanho máximo de uma Resposta. |
| `enviar` | `false` | Liga o envio deste Grupo. É o único interruptor: o comando `tick` não tem opção de enviar. Tem de ser `true` ou `false` sem aspas; qualquer outro valor aborta o Tick. |
| `configuracao_envio` | (nenhuma) | Apelido da Configuração do malote que envia. Obrigatória com `enviar = true`. |
| `max_respostas_hora` | 6 | Limite do Grupo: Envios por hora. A Candidata sem vaga nem vai ao modelo, e o descarte fica na Trilha. |
| `pesquisa_web` | `false` | Deixa o modelo pesquisar na web e abrir página pública quando o contexto da pasta não basta. Muda o pedido e aceita `web` como base da Resposta. **Não libera nem tranca ferramenta**: isso é do cliente do agente (ver "Só pesquisa"). |
| `espera_transcricao_s` | 0 | Segundos que uma mensagem só de áudio espera pela transcrição do malote antes de ser avaliada sem ela. Zero não espera. A transcrição concluída vale como o texto da mensagem, inclusive para os Gatilhos. Mantenha abaixo de `max_idade_min`. |
| `marcar_encaminhamento` | `false` | Pede ao modelo que marque a Resposta que manda a pessoa falar com um humano responsável; a Trilha ganha `"encaminhar": true`. O Atento não avisa ninguém: isso é de quem instala. |
| `modo` | `default` | Modo de permissão repassado ao `paseo run`. |
| `espera_do_modelo_s` | 40 | Espera máxima pelo modelo. |
| `prazo_total_s` | 100 | Prazo do Grupo no Tick. Estourou, o Grupo falha e os outros seguem. Com N Grupos, o Tick pode durar até a soma dos prazos. |
| `retencao_trilha_dias` | 30 | Dias que a Trilha guarda texto de terceiros. |

## Só pesquisa

O pedido é instrução, não tranca. Com o Claude Code, a garantia vem do `.claude/settings.json` da `pasta` do Grupo, com o hook `exemplos/porteiro-de-pesquisa.py` copiado para fora da pasta:

```json
{
  "permissions": {"deny": ["Read", "Write", "Edit", "NotebookEdit", "Bash", "Glob", "Grep", "Agent", "Task", "Skill", "mcp__paseo"]},
  "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "python3 -I /caminho/fora/da/pasta/porteiro-de-pesquisa.py || exit 2"}]}]}
}
```

`WebFetch` não está no `deny` de propósito: uma regra `deny` vale mesmo com o hook dizendo `allow`, e quem decide a abertura de página é o porteiro, que libera só `http` e `https` para um nome que resolve apenas para endereço da internet pública e nega o resto. Ele julga o destino, não o conteúdo, e **não cobre** redirecionamento para endereço interno depois da checagem nem DNS que muda entre a checagem e a abertura (não medidos). Quem libera o WebSearch sem pessoa na frente é o hook: `permissions.allow` no projeto não liberou (medido no Claude Code 2.1.340). Se o hook falhar ao rodar, o Claude Code segue o fluxo de permissão normal, e sem `WebFetch` no `deny` isso o deixaria solto: por isso o comando termina em `|| exit 2` (hook que quebra bloqueia) e o porteiro tem prazo interno para a resolução do nome (a que passa do prazo é negada). O `|| exit 2` não cobre um hook que o cliente interrompe por tempo. Meça no seu servidor, com um agente descartável, antes de ligar o envio.

Com `anexos` ligado, a consulta que leva imagem ou PDF não abre página: o Tick grava o arquivo `.atento-anexos-em-consulta` na `pasta` do Grupo enquanto ela dura (e o apaga depois, também em falha), e o porteiro nega `WebFetch` quando o `cwd` que o cliente lhe passa, que é a pasta do Grupo, tem esse arquivo. Sem `cwd` na entrada, o porteiro nega `WebFetch` sempre. A busca (`WebSearch`) continua liberada, e é um canal de saída de dados que o porteiro não fecha. Um porteiro anterior a esta versão não conhece a marca: `trocar-porteiro` o atualiza, e a sonda de anexo reprova o que não a conhece.

A consulta pode levar mais que os 40 s padrão de `espera_do_modelo_s`: meça e ajuste junto com `prazo_total_s`.

## Dependência do Paseo

Além de `paseo run`, `paseo ls` e `paseo agent archive`, o Atento chama `paseo workspace ls --background --json` uma vez por Tick, para conferir o workspace de cada Grupo (a opção `--background` inclui os workspaces em segundo plano, que a listagem comum não traz). Medido no Paseo 0.19.3. Sem o comando, ou com a resposta fora do formato (`workspaceId` e `cwd` por workspace), todos os Grupos falham em todo Tick.

## Conflitos entre Grupos

Antes de ler o malote, o Tick recusa o conjunto inteiro (saída 1, motivo no erro padrão) se dois Grupos repetirem `nome` (sem distinguir maiúscula de minúscula), `endereco`, `conversa_id`, `workspace` ou `pasta` (pelo caminho real, e uma pasta dentro da outra também conta). O Atento não sabe qual dos dois está certo, e dois Grupos no mesmo endereço respondem em dobro. A Parada de Emergência global vence o conflito.

## Arquivo global: Limite Total

`atento.toml`, no mesmo diretório dos Grupos, é opcional. O nome é reservado: um Grupo não pode ter esse nome de arquivo.

| Chave | Padrão | O que faz |
|---|---|---|
| `max_respostas_hora_total` | 12 | Limite Total: Envios por hora, somando todos os Grupos que enviam. Inteiro maior que zero. Chave desconhecida ou valor inválido aborta o Tick. |

O contador fica na pasta de estado do Atento, fora das pastas dos Grupos, com uma trava de arquivo (só Unix). A Candidata que o teto total deixa sem vaga não vai ao modelo, e a Resposta decidida que o teto descarta sai do estado; cada descarte vai à Trilha com o motivo `limite total`, ao erro padrão com o Grupo, e o Tick sai com código 1. Grupo com `enviar = false` não gasta nem é cortado. Os Grupos gastam o teto na ordem dos arquivos. Apagar o estado zera o contador.

## Arquivos da Parada de Emergência

| Arquivo | Para quê |
|---|---|
| `PARAR` na pasta de estado do Atento (a que contém as pastas dos Grupos) | Para todos os Grupos |
| `PARAR` na pasta de estado do Grupo | Para só aquele Grupo |

O conteúdo não importa: vale a existência. Como parar e religar: `docs/guias/parar-o-atento.md`. `PARAR` não pode ser o `nome` de um Grupo.

## Tabela `[ambiente]`

Variáveis de ambiente repassadas ao modelo, uma por linha. O Atento só repassa o que está aqui e não garante que isso isole a sessão do modelo. Quem instala confere.
