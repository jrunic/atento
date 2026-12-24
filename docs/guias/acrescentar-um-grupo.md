---
id: 202612241603
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como acrescentar um Grupo a uma instalação que já roda, em dry-run, testar o que a Persona responderia e ligar o envio depois da aprovação do dono do Grupo
tags: [guia, personalizacao, grupo, envio]
---

# Acrescentar um Grupo

Nível 2 de [Personalizar o Atento](personalizar-o-atento.md). Você tem uma instalação que já roda (veja [Instalar o Atento em um servidor](instalar-em-servidor.md)) e quer vigiar mais um grupo de WhatsApp. O caminho termina com o envio desligado; ligar o envio é o último passo e tem condições.

Os comandos usam o script de exemplo `exemplos/grupo.py`, descrito em [Exemplo: criar e operar Grupos](../referencias/exemplo-grupo.md). Rode-os de dentro do clone do Atento, com as variáveis do cliente do malote no ambiente da sua sessão (`MALOTE_CHAVE_DE_ACESSO` e `MALOTE_SERVIDOR`); não as ponha na linha de comando nem em arquivo do repositório.

## Antes de começar, com o dono do Grupo

Confirme, grupo a grupo:

1. Qual é o grupo e quem está nele.
2. Que ele aceita a Persona respondendo sozinha ali, sabendo que ninguém revisa antes. Peça isso por escrito e guarde.
3. Que **qualquer participante pode perguntar** à Persona, inclusive um cliente, e a resposta sai sem aprovação.
4. Que preço, emissão e alteração continuam com uma pessoa: a Persona só tem o material do Grupo.

Se a Persona é nova no WhatsApp, comece com poucos Grupos, um de cada vez. O número de Grupos também tem teto: a rotina atende um Grupo depois do outro e é interrompida pelo teto de tempo (veja [Agendar o Tick](agendar-o-tick.md#o-teto-e-o-intervalo)).

## 1. Colocar a Persona no grupo e achar a conversa

O dono adiciona o número da Persona ao grupo e alguém manda uma mensagem, para o grupo aparecer no malote. Depois liste:

```bash
cd ~/atento
python3 exemplos/grupo.py listar
```

Cada linha traz o identificador da conversa, o assunto e a situação (`sem configuração`, `<nome> (ensaio)` ou `<nome> (ENVIA)`). Anote o identificador do grupo certo e confira o nome com o dono.

## 2. Escrever o material do Grupo

Crie um arquivo com o que a Persona pode dizer **neste** Grupo: datas, cidades, programação com a data escrita em cada dia, o que ainda está "a confirmar". **Tudo o que estiver nele pode aparecer numa resposta, para qualquer pessoa do grupo.** Documento, valores, dados de saúde, localizador de reserva e qualquer coisa de outro cliente ficam de fora. Mostre o arquivo ao dono antes de seguir.

## 3. Criar o Grupo, em dry-run

Escolha um nome curto (minúsculas sem acento, números e hífen):

```bash
python3 exemplos/grupo.py criar grupo-exemplo \
    --conversa <identificador-do-passo-1> \
    --material ~/material-grupo-exemplo.md \
    --modelo ~/.config/atento/<um-grupo-que-ja-existe>.toml \
    --regras-modelo exemplos/regras-modelo.txt \
    --apresentacao "Você é a Persona, assistente do grupo." \
    --pasta-base ~/grupos
```

O que ele cria: a pasta do Workspace do Grupo (com o `CONTEXTO.md`, as regras e a Trava do modelo), o workspace do Paseo e o `grupo-exemplo.toml`, com `enviar = false`. Um Grupo não vê o material do outro. A pasta fica **fora de repositório git** e **nunca é a de um projeto real**: o Atento não reconhece uma pasta de projeto, e o cliente do modelo guardaria a memória pela raiz do repositório, dividindo-a entre Grupos. O exemplo recusa o que contraria isso. Para um grupo em outro fuso, acrescente `--fuso` com a diferença para UTC.

## 4. Conferir a menção

O número que o WhatsApp escreve numa menção pode ser o telefone ou um identificador de conta de 15 dígitos, e pode não ser o que você espera. **Copie `persona_tokens` de uma menção real à Persona, feita no próprio grupo**, e ponha no `grupo-exemplo.toml`. Com o valor errado a Persona fica muda sem aviso; a Trilha de Decisões registra a "Menção desconhecida" para você achar.

## 5. Testar sem enviar

Peça ao dono duas ou três perguntas ao grupo, citando a Persona pelo nome. **Nada aparece no grupo**, então avise que é um teste. Espere o próximo Tick e leia o que ela teria respondido:

```bash
tail -n 5 ~/.local/state/atento/grupo-exemplo/decisoes.jsonl
```

Corrija o `CONTEXTO.md` ou as regras da pasta do Grupo ([Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md)) e repita até as respostas servirem.

## 6. Ligar o envio

**Só com a aprovação do dono do Grupo.** O comando pede a confirmação com um sinalizador; ele é um lembrete, não prova a aprovação, e **não se delega a um agente**: quem decide é uma pessoa.

```bash
python3 exemplos/grupo.py ligar grupo-exemplo --configuracao-envio <apelido-da-configuracao-do-malote> --aprovado-pelo-dono
```

Antes de gravar `enviar = true`, o comando roda a **sonda**: pede a um modelo descartável, nas mesmas condições do Tick, que tente ler, gravar, rodar comando e agendar, e confere que só a pesquisa na web funciona. Se a sonda reprovar, a saída diz o motivo e o envio **não liga**. Se o Grupo já enviava, a mensagem manda parar o Grupo (`parar`, abaixo). O que a sonda mede, e o que ela confia no modelo para dizer, está em [Exemplo: criar e operar Grupos](../referencias/exemplo-grupo.md#sondar-e-ligar).

**A sonda vale para o instante em que rodou.** Repita-a ao mudar o modo, o provider, o modelo, o cliente do agente ou a Trava do modelo. Ela mede a Trava do modelo do cliente que roda a sessão; outro cliente exige a Trava do modelo dele.

## 7. Parar e religar

```bash
python3 exemplos/grupo.py parar grupo-exemplo
python3 exemplos/grupo.py religar grupo-exemplo
```

`parar` cria o arquivo de Parada de Emergência do Grupo; para todos os Grupos de uma vez, veja [Parar o Atento](parar-o-atento.md). O que chegou enquanto o Grupo estava parado não é respondido depois.

## Se não responder

1. A mensagem citou a Persona (o Gatilho `nome` e o acento, ou a menção com o número certo)?
2. Passou o tempo de um Tick, mais o Debounce?
3. O Grupo está parado? Confira se existe o arquivo `PARAR` na pasta de estado do Grupo ou na pasta de estado do Atento.
4. O que foi decidido: leia as últimas linhas da Trilha de Decisões e procure "limite do Grupo" ou "silencio".
5. O Paseo lista o workspace do Grupo em segundo plano? `paseo workspace ls --background --json`. O Atento e o exemplo listam e arquivam os agentes com `--background`; sem a opção, a lista vem vazia.

**Como saber que deu certo:** depois do passo 5, existe `~/.local/state/atento/grupo-exemplo/estado.json` e o Tick sai com 0: o Tick reconhece o Grupo novo. Depois do passo 6, o `listar` mostra `grupo-exemplo (ENVIA)` e a resposta a uma pergunta de teste chega ao celular de quem perguntou.
