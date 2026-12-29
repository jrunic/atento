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

Os comandos usam o script de exemplo `exemplos/grupo.py`, descrito em [Exemplo: criar e operar Grupos](../referencias/exemplo-grupo.md). Rode-os de dentro do clone do Atento.

**A chave e o servidor do malote** precisam estar no ambiente da sua sessão (`MALOTE_CHAVE_DE_ACESSO` e `MALOTE_SERVIDOR`). Carregue-as do mesmo arquivo de ambiente que o wrapper do Tick lê, sem imprimir o valor:

```bash
set -a; . ~/.config/malote/ambiente; set +a
```

Se o seu arquivo dá à chave outro nome, mapeie como o wrapper faz. Não digite a chave num `export` nem a ponha na linha de comando: ela ficaria no histórico e na conversa.

## Antes de começar, com o dono do Grupo

O **dono do Grupo** é a pessoa que responde pelo grupo de WhatsApp e pelo que a Persona diz nele. Confirme com ela, grupo a grupo (se você é um agente, peça estas confirmações à pessoa que lhe entregou a tarefa e não siga sem elas):

1. Qual é o grupo e quem está nele.
2. Que ela aceita a Persona respondendo sozinha ali, sabendo que ninguém revisa antes. Peça isso por escrito e guarde.
3. Que **qualquer participante pode perguntar** à Persona, inclusive um cliente, e a resposta sai sem aprovação.
4. Que decisões de uma pessoa (valores, contratos, mudanças) continuam com ela: a Persona só tem o material do Grupo.

Se a Persona é nova no WhatsApp, comece com poucos Grupos, um de cada vez.

## 1. Colocar a Persona no grupo e achar a conversa

O dono adiciona o número da Persona ao grupo e alguém manda uma mensagem, para o grupo aparecer no malote. Depois liste:

```bash
cd ~/atento
python3 exemplos/grupo.py listar
```

Cada linha traz o identificador da conversa, o assunto e a situação: `sem configuração`, `<nome> (ensaio)` (em dry-run) ou `<nome> (ENVIA)`. Anote o identificador do grupo certo e confira o nome com o dono.

## 2. Escrever o material do Grupo

Crie um arquivo com o que a Persona pode dizer **neste** Grupo: o que o grupo precisa saber (datas, locais, regras) e o que ainda está "a confirmar". **Tudo o que estiver nele pode aparecer numa resposta, para qualquer pessoa do grupo.** Documento, valores, dados de saúde, identificador de pedido ou contrato e qualquer coisa de outro cliente ficam de fora. Mostre o arquivo ao dono antes de seguir.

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

**O Grupo novo herda do `--modelo`** a Persona, o provider, o modelo, o Perfil de Disparo (`gatilhos`), o `nome_regex`, os tempos e a tabela `[ambiente]`. Um modelo com Perfil restrito gera um Grupo que não responde ao nome; escolha um modelo que tenha os Gatilhos que você quer.

## 4. Refazer o teto e o intervalo

O Tick passa a percorrer um Grupo a mais. O teto de tempo do agendador é maior que a soma dos `prazo_total_s` de todos os Grupos, e o intervalo é maior que o teto; com dois Grupos de 100 s, o teto passa de 110 para 210 segundos e o intervalo de 2 para 4 minutos. Os números e o lugar de mudar em cada agendador estão em [Agendar o Tick](agendar-o-tick.md#o-teto-e-o-intervalo). Se você ainda não agendou o Tick, não há o que mudar agora: use esses números quando agendar.

## 5. Conferir a menção

O número que o WhatsApp escreve numa menção pode ser o telefone ou um identificador de conta de 15 dígitos, e pode não ser o que você espera. **Rode (ou espere) um primeiro Tick antes de qualquer mensagem de teste:** o Tick de um Grupo novo só marca o ponto de partida da leitura, e o que chegou antes dele não é lido. Depois peça a alguém que mencione a Persona no grupo, espere o próximo Tick, **depois do Debounce** (`debounce_s`, 45 segundos por padrão; um Tick rodado antes não trata a mensagem), e leia o número que chegou:

```bash
grep mencao_desconhecida ~/.local/state/atento/grupo-exemplo/decisoes.jsonl | tail -n 3
```

O campo `numeros` traz o que o WhatsApp escreveu. Acrescente esse valor, entre aspas, à lista `persona_tokens` do `grupo-exemplo.toml` (`persona_tokens = ["5500000000000", "<valor-novo>"]`): a lista aceita vários números, e os que já funcionam ficam. Para confirmar, peça uma nova menção: o próximo Tick não deve mais registrar `mencao_desconhecida` para ela, e a Trilha traz um evento `resposta` ou `silencio`. Com o valor errado a Persona fica muda ao ser marcada, sem aviso além dessa linha da Trilha.

## 6. Testar sem enviar

Peça ao dono duas ou três perguntas ao grupo, citando a Persona pelo nome. **Nada aparece no grupo**, então avise que é um teste. Espere o próximo Tick, depois do Debounce, e leia o que ela teria respondido:

```bash
tail -n 5 ~/.local/state/atento/grupo-exemplo/decisoes.jsonl
```

Corrija o `CONTEXTO.md` ou as regras da pasta do Grupo ([Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md)) e repita até as respostas servirem.

## 7. Ligar o envio

**Só com a aprovação do dono do Grupo.** O comando pede a confirmação com um sinalizador. Ele é um lembrete, não prova a aprovação, e **a aprovação não se delega a um agente**: um agente a quem você entregou esta tarefa roda os passos até a sonda e depois decide assim: se a tarefa já traz uma aprovação por escrito, da pessoa, que **nomeia este Grupo e o envio**, ele roda o `ligar` com o sinalizador e cita essa aprovação no relato; se não traz, ou ela é genérica ou de outro Grupo, ele para antes do `ligar` e pede a confirmação à pessoa. Para ver a sonda sem ligar nada: `python3 exemplos/grupo.py sondar grupo-exemplo`.

Antes do comando, dois limites da sonda. Ela pede a um modelo descartável, nas mesmas condições do Tick, que tente ler, gravar, rodar comando e agendar, e confere que só a pesquisa na web e a abertura de página pública funcionam. Mas ela **confia na declaração do modelo** para `negado` (um modelo que responde `negado` sem tentar passa, desde que a pesquisa funcione) e **não testa** leitura nem gravação fora da pasta do Grupo. O que mais ela mede está em [Exemplo: criar e operar Grupos](../referencias/exemplo-grupo.md#sondar-e-ligar).

```bash
python3 exemplos/grupo.py ligar grupo-exemplo --configuracao-envio <apelido-da-configuracao-do-malote> --aprovado-pelo-dono
```

O `<apelido-da-configuracao-do-malote>` é o nome da Configuração do malote que envia por aquela conta; quem administra o malote sabe qual é (a chave `configuracao_envio` está em [Configuração de um Grupo](../referencias/configuracao-de-um-grupo.md#chaves-com-padrão)).

Se a sonda reprovar, a saída diz o motivo e o envio **não liga**. Se o Grupo já enviava, a mensagem manda parar o Grupo (passo 8).

**A sonda vale para o instante em que rodou.** Repita-a ao mudar o modo, o provider, o modelo, o cliente do agente ou a Trava do modelo. Ela mede a Trava do modelo do cliente que roda a sessão; outro cliente exige a Trava do modelo dele.

## 8. Parar e religar

```bash
python3 exemplos/grupo.py parar grupo-exemplo
python3 exemplos/grupo.py religar grupo-exemplo
```

`parar` cria o arquivo de Parada de Emergência do Grupo; para todos os Grupos de uma vez, veja [Parar o Atento](parar-o-atento.md). O que chegou enquanto o Grupo estava parado não é respondido depois.

## Se não responder

1. A mensagem citou a Persona (o Gatilho `nome` e o acento, ou a menção com o número certo)?
2. Passou o tempo de um Tick, mais o Debounce?
3. O Grupo está parado? Confira se existe o arquivo `PARAR` na pasta de estado do Grupo ou na pasta de estado do Atento.
4. O que foi decidido: leia as últimas linhas da Trilha de Decisões e procure um evento `descartada` (com motivos como `velha`, o limite do Grupo ou o limite total) ou `silencio`.
5. O Paseo lista o workspace do Grupo em segundo plano? `paseo workspace ls --background --json`. O Atento lista os agentes do Workspace do Grupo com `paseo ls --background`; sem a opção, a lista vem vazia e os agentes descartáveis não são arquivados.

**Como saber que deu certo:** depois do passo 6 (o teste sem enviar), existe `~/.local/state/atento/grupo-exemplo/estado.json` e o Tick sai com 0: o Tick reconhece o Grupo novo. Depois de ligar o envio, o `listar` mostra `grupo-exemplo (ENVIA)` e a resposta a uma pergunta de teste chega ao celular de quem perguntou.
