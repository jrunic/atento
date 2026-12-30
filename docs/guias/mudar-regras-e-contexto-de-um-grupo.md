---
id: 202612241602
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como mudar o tom, o material, os limites e os Gatilhos de um Grupo que já roda, ver o efeito na Trilha de Decisões e medir a mudança com a repetição de um dia
tags: [guia, personalizacao, configuracao, regras]
---

# Mudar as regras e o contexto de um Grupo

Nível 1 de [Personalizar o Atento](personalizar-o-atento.md): tudo aqui é arquivo de texto, sem código. Vale para um Grupo que já foi instalado.

## Antes de editar: o Grupo envia?

- **Grupo em dry-run** (`enviar = false`): edite à vontade. O que a Persona responderia aparece só na Trilha de Decisões.
- **Grupo que já envia:** o próximo Tick responde a terceiros com a regra nova, sem ninguém conferir. Desligue o envio antes (`enviar = false`, o único valor que se grava à mão), edite, confira a Trilha como no passo 4 e volte com o comando `ligar`, que roda a sonda e pede a aprovação do dono do Grupo ([Acrescentar um Grupo](acrescentar-um-grupo.md#7-ligar-o-envio)).
- **`enviar` nunca vira `true` à mão.** Só o `ligar` o liga, depois da sonda. Mudar `modo`, `provider`, `modelo` ou a tabela `[ambiente]` muda o que a sonda mediu: rode a sonda de novo, com o envio desligado até ela passar.

## O que mora onde

| O quê | Onde | Muda |
|---|---|---|
| Material e instruções do Grupo | `CONTEXTO.md` na pasta do Workspace do Grupo | o que a Persona sabe e diz neste Grupo |
| Tom e formato | O arquivo de regras da mesma pasta (a chave `regras`) | como ela responde |
| Chaves do Grupo | `<nome>.toml` no diretório de configuração | Gatilhos, limites, tempos |
| Limite somado de todos os Grupos | `atento.toml`, no mesmo diretório | o Limite Total |

As chaves e os padrões estão em [Configuração de um Grupo](../referencias/configuracao-de-um-grupo.md). Os arquivos da pasta valem no próximo pedido ao modelo, sem reiniciar nada.

## 1. Mudar o material e as regras

Edite o `CONTEXTO.md` ou o arquivo de regras na pasta do Workspace do Grupo. **Tudo o que estiver ali pode aparecer numa resposta, para qualquer pessoa do grupo.** Documento, valores, dados de saúde e informação de outro cliente ou outro grupo não entram. Marque o que ainda não está confirmado como "a confirmar".

## 2. Mudar chaves do Grupo

Edite o `<nome>.toml`. Três cuidados:

- **Chave que o Atento não conhece aborta o Grupo**, com o nome da chave no erro. Um erro de digitação aparece no primeiro Tick, não depois.
- **A tabela `[ambiente]` fica por último no arquivo.** Em TOML, toda chave escrita depois do cabeçalho de uma tabela pertence a ela. Uma chave de Grupo (por exemplo `max_respostas_hora`) escrita abaixo de `[ambiente]` vira variável de ambiente do modelo, sem erro e sem efeito. Se uma mudança "não pega", confira primeiro a posição da chave.
- **`nome_regex` reconhece o nome da Persona com e sem acento, e vai entre aspas simples.** Quem escreve no celular costuma omitir o acento. Para uma Persona chamada "Ágata":

```toml
nome_regex = '(?i)\b[áa]gata\b'
```

Entre aspas duplas, `\b` vira outro caractere: o arquivo continua válido, a expressão nunca casa e a Persona fica muda sem erro. Teste a expressão **lida do arquivo**, com as duas grafias:

```bash
python3 -c "import re, sys, tomllib; r = tomllib.load(open(sys.argv[1], 'rb'))['nome_regex']; print(bool(re.search(r, 'Ágata, que horas são?', re.I)), bool(re.search(r, 'agata, que horas?', re.I)))" ~/.config/atento/<nome-do-grupo>.toml
```

Esperado: `True True`.

## 3. Mudar o Perfil e os limites

- O **Perfil de Disparo** é a chave `gatilhos`: a lista dos Gatilhos que valem neste Grupo, entre `marcacao`, `citacao`, `nome` e `continuacao`. Sem a chave, valem os quatro.
- O **Limite do Grupo** é `max_respostas_hora`. O **Limite Total**, somando todos os Grupos que enviam, é `max_respostas_hora_total` no `atento.toml`. Detalhes em [Arquivo global: Limite Total](../referencias/configuracao-de-um-grupo.md#arquivo-global-limite-total).
- Mudar `debounce_s`, `max_idade_min`, `janela_min` ou `max_candidatas_por_lote` muda quantas mensagens viram Candidata e quantas vão ao modelo.

## 4. Ver o efeito sem enviar

Espere o próximo Tick, **depois do Debounce** (`debounce_s`, 45 segundos por padrão: a mensagem só é avaliada depois dele; um Tick rodado antes não a trata) (num Grupo que nunca rodou, o primeiro Tick só marca o ponto de partida da leitura: rode-o antes de simular a pergunta) e leia a Trilha de Decisões do Grupo, que fica na pasta de estado dele:

```bash
tail -n 5 ~/.local/state/atento/<nome-do-grupo>/decisoes.jsonl
```

Cada linha é um evento, com o campo `evento`:

| `evento` | O que diz |
|---|---|
| `resposta` | a Resposta que a Persona daria, com o Gatilho que a provocou |
| `silencio` | o modelo calou, com o motivo |
| `anexo_omitido` | um arquivo que não entrou na consulta, com o motivo (`não chegou`, `tipo não aceito`, `tempo esgotado` e outros); só o id do anexo e as Candidatas a que valeria, nunca conteúdo ([Ligar imagem e PDF](ligar-anexos-em-um-grupo.md)) |
| `descartada` | a Candidata foi cortada antes do modelo, com o motivo (`velha`, limite do Grupo, limite total, `teto de consultas`, entre outros) |
| `omitida` | a Resposta decidida não coube (por exemplo, no limite), com o motivo |
| `recusada` | a validação recusou a Resposta do modelo, com o motivo (por exemplo, "ref fora das candidatas"): nada foi enviado |
| `mencao_desconhecida` | uma menção `@número` que não está em `persona_tokens` |
| `envio` | o estado de um Envio (só em Grupo que envia) |

Outros eventos (`expirada`, `cursor_reiniciado`, `edicao_ignorada`) são o funcionamento do Tick; o motivo está no campo `motivo` (a edição de uma mensagem que já chegou ao teto de consultas, cuja Resposta já foi decidida, é `edicao_ignorada` com o motivo `teto de consultas`: a Resposta anterior segue para o Envio). A Trilha guarda texto de terceiros e é só sua: não a copie para fora do servidor.

## 5. Atualizar o porteiro de um Grupo já criado

Um Grupo criado antes da página pública tem o `WebFetch` no `deny` do `.claude/settings.json` e o porteiro antigo. O pedido novo oferece abrir página pública; sem a troca, a Persona não a abre (o `WebFetch` é negado), sem dano e sem a função. Troque com `python3 exemplos/grupo.py trocar-porteiro NOME` (pare antes um Grupo que envia: o comando avisa). Ele grava a Trava do modelo nova, roda a sonda e, se a sonda reprovar, falhar ou for interrompida (Ctrl+C, `kill`, queda da sessão), devolve os dois arquivos como estavam. Duas condições: o porteiro que já está no diretório de configuração com o nome novo tem de ser igual ao do exemplo (ele é compartilhado; se diferir, o comando recusa), e a entrada de hook do Grupo tem de apontar para um dos dois nomes de porteiro do exemplo. Um hook com outro nome (um `porteiro.py` de versão antiga da referência) não é reconhecido: tire a entrada dele do `settings.json` à mão antes, senão o hook antigo segue negando `WebFetch` e a sonda reprova por a página pública não abrir.

## 6. Medir antes de ligar a mudança

Para mudar Gatilhos ou tempos, não espere o dia seguinte: repita um dia que já aconteceu com o Perfil novo e compare com o antigo, como diz [Repetir um dia](repetir-um-dia.md#medir-um-perfil-novo). A repetição **não** reproduz o texto de uma mensagem como era na hora, nem corta pelo Limite do Grupo, nem repete uma consulta que falhou: a lista completa está em [O que a repetição não reproduz](repetir-um-dia.md#o-que-a-repetição-não-reproduz). Use-a para decidir entre dois Perfis, não como previsão exata.

Se a Resposta ignora a regra, confira que o texto está no arquivo que a chave `regras` aponta e reescreva a regra mais curta e direta.

**Como saber que deu certo:** depois de mudar a regra, o próximo Tick que tratar uma Candidata grava na Trilha um evento `resposta` ou `silencio` que já reflete a regra nova. Se a Trilha não trouxer linha nova, procure, nesta ordem: um evento `descartada` com o motivo (mensagem velha demais, limite); um `mencao_desconhecida` (o número da menção não está em `persona_tokens`); nenhuma linha, e então a Persona não foi chamada pelo nome (o Gatilho `nome` e o acento), a mensagem ainda está no Debounce ou o Grupo está parado.
