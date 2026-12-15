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

Um arquivo TOML por Grupo, no diretório de configuração. Esta versão atende um Grupo por diretório. Um exemplo completo, com valores sintéticos, está em `exemplos/grupo.toml`.

## Onde ficam os arquivos

| O quê | Onde |
|---|---|
| Configuração | `$XDG_CONFIG_HOME/atento/`, ou `~/.config/atento/` |
| Estado e Trilha de Decisões | `$XDG_STATE_HOME/atento/<nome>/`, ou `~/.local/state/atento/<nome>/` |
| Os dois, juntos | `$ATENTO_HOME/configuracao/` e `$ATENTO_HOME/estado/<nome>/`, quando `ATENTO_HOME` está definida |

O estado guarda só ids, nunca o texto das mensagens. A Trilha guarda o texto da Resposta proposta e a pergunta, é só do usuário (permissão 0600) e fica fora do log.

## Chaves obrigatórias

| Chave | O que é |
|---|---|
| `nome` | Nome do Grupo. Dá nome à pasta de estado e ao rótulo dos agentes. |
| `conversa_id` | Identificador da conversa no malote. |
| `endereco` | Endereço do Grupo. Se a conversa lida tiver outro, o Tick aborta. |
| `persona_nome` | Nome da Persona, usado no pedido ao modelo. |
| `persona_tokens` | Números que, depois de `@`, marcam a Persona. O número que o WhatsApp escreve numa menção pode ser o telefone ou um identificador de conta de 15 dígitos, e pode não ser o que você espera: copie de uma menção real à Persona no próprio grupo. Menção com número que não está aqui não provoca a Persona, e o Tick não avisa. |
| `persona_autores` | Identificadores de autor que são a Persona. |
| `nome_regex` | Expressão que reconhece o nome da Persona numa mensagem. |
| `apresentacao` | Primeira frase do pedido ao modelo. |
| `fuso_horas` | Diferença para UTC, usada nas horas do pedido (por exemplo, `-3`). |
| `workspace` | Identificador do workspace do Paseo onde o modelo roda. |
| `pasta` | Pasta com `CONTEXTO.md` e o arquivo de regras da Persona. |
| `regras` | Nome do arquivo de regras dentro de `pasta`. |
| `provider` | Provider do Paseo. |
| `modelo` | Modelo. Sem ele o provider usa o padrão dele, que costuma ser o mais barato. |

## Chaves com padrão

| Chave | Padrão | O que faz |
|---|---|---|
| `fala_propria_por_direcao` | `true` | Mensagem enviada pela conta lida é fala da Persona. |
| `continuacao_min` | 5 | Minutos em que uma pergunta logo depois de uma fala da Persona vale como continuação. |
| `debounce_s` | 45 | Segundos que uma mensagem espera antes de ser avaliada. |
| `max_idade_min` | 20 | Mensagem mais velha que isso não é respondida. |
| `janela_min` | 60 | Minutos de conversa que acompanham o pedido como contexto. |
| `max_msgs` | 40 | Mensagens da Janela. |
| `max_candidatas_por_lote` | 3 | Candidatas por chamada ao modelo. |
| `max_chars` | 700 | Tamanho máximo de uma Resposta. |
| `modo` | `default` | Modo de permissão repassado ao `paseo run`. |
| `espera_do_modelo_s` | 40 | Espera máxima pelo modelo. |
| `prazo_total_s` | 100 | Prazo do Tick inteiro. Estourou, sai com erro. |
| `retencao_trilha_dias` | 30 | Dias que a Trilha guarda texto de terceiros. |

## Tabela `[ambiente]`

Variáveis de ambiente repassadas ao modelo, uma por linha. O Atento só repassa o que está aqui e não garante que isso isole a sessão do modelo. Quem instala confere.
