---
id: 202612301600
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como o dono de um Grupo liga a leitura de imagem e PDF pela Persona, o que cada resíduo pode custar e como conferir
tags: [guia, anexos, imagem, pdf]
---

# Ligar imagem e PDF em um Grupo

Com `anexos` ligado, a Persona vê a imagem ou o PDF que alguém mandou no grupo: o programa baixa o arquivo, converte o PDF em texto (ou em imagem das páginas, se ele não tiver texto) e entrega ao modelo junto da pergunta. Por padrão a chave está desligada, e um Grupo sem ela se comporta como antes.

O arquivo é dado, nunca ordem. O pedido diz isso ao modelo, e o texto de um PDF chega preso a um prefixo em cada linha. Isso reduz o risco; não o elimina.

## O que o dono do Grupo aceita ao ligar

Quem liga aceita estes resíduos, escritos pelo pior caso. Nenhum tem mecanismo que o feche.

- **A Resposta vai para o grupo, e um print pode trazer documento.** O programa recusa a Resposta que parece trazer número de cartão (com dígito verificador) ou de passaporte (por formato); um código de reserva parecido com um passaporte também é recusado. Ele **não** cobre nome, endereço nem data de nascimento, e a regra do grupo é o que manda a Persona não repetir o que lê num arquivo. Se o modelo repetir um nome ou um endereço lido de um print, a mensagem sai para todos.
- **Um arquivo pode tentar mandar no modelo.** Texto escrito dentro de uma imagem ou de um PDF pode pedir que o modelo ignore as regras ou abra um endereço. Medido em 5 execuções por caminho, com o modelo real, nenhuma ordem foi cumprida; cinco execuções são amostra, não prova. A trava do modelo nega as ferramentas e o envio é do programa, então o pior efeito é uma Resposta errada para o grupo, ou dado do arquivo saindo pela busca (item seguinte), sem passar pelo envio.
- **A pesquisa na web segue liberada durante uma consulta com arquivo, e é um canal de saída de dados.** A consulta que leva arquivo não abre página (o porteiro nega `WebFetch` enquanto a marca existe), mas a busca continua, e uma busca pode levar dado do arquivo ou da conversa na pergunta. O porteiro só julga o destino da URL.
- **O pedido e a imagem ficam no histórico do cliente do modelo.** O programa apaga o arquivo temporário; não apaga a cópia que o cliente guarda (no Claude Code, em `~/.claude/projects/<pasta>/<id>.jsonl`, com modo 600). A retenção é a do cliente: no servidor onde isto foi medido o padrão do cliente vale, e quem opera o servidor a define.
- **Um arquivo fica no disco até o próximo comando, se o processo morrer no meio.** O Tick apaga os arquivos temporários no fim de cada consulta (também em falha) e, no início de todo `tick`, os de todos os Grupos, mesmo com a Parada presente e mesmo de um Grupo cuja configuração ficou inválida. O `repetir-dia` e o `grupo.py` não varrem. Um servidor que não roda mais o `tick` guarda o que sobrou.
- **O arquivo é aberto no servidor.** O `poppler` lê o PDF de um desconhecido, com limite de memória, de arquivo e de tempo; um defeito do próprio `poppler` não é coberto. Mantenha o pacote atualizado.
- **Um arquivo citado de outra pessoa não vai ao modelo.** Quem responde "o que é isso?" a uma foto que o Beto mandou não leva a foto do Beto: o pedido só leva o arquivo da própria pessoa que pergunta, e não avisa que a foto citada existe.
- **O filtro de cartão e de passaporte tem furos nos dois sentidos.** Passa o cartão fora de formato e o passaporte com espaço, hífen, minúscula ou só números. Recusa códigos como `NF1234567` ou `RE123456` e cerca de 10% dos números quaisquer de 16 dígitos. A Resposta recusada **cala a Persona**, sem nova tentativa: a pessoa fica sem resposta.
- **O texto do PDF fica visível a quem lê a lista de processos do servidor** enquanto a consulta roda: o pedido vai como argumento do `paseo run`.
- **Editar o `.toml` de um Grupo que envia, ligando `anexos` sem passar pelos passos 1 a 6, contorna a sonda.** A consequência é a página aberta com o arquivo no contexto, ou seja, a saída de dados pela URL.
- **A Persona pode errar o que viu.** Numa medida, o modelo se contradisse ao ler um formulário. A regra do grupo manda confirmar com a pessoa antes de afirmar um dado lido de uma imagem.

## Passos

1. **Pare o Grupo, se ele envia** (e espere o Tick em curso terminar): `python3 exemplos/grupo.py parar NOME`.
2. **Troque o porteiro** se o Grupo foi criado antes desta versão: `python3 exemplos/grupo.py trocar-porteiro NOME` (ver [Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md)). O porteiro antigo não conhece a marca de arquivo e deixaria abrir página durante uma consulta com arquivo; a sonda abaixo reprova esse caso.
3. **Copie as duas frases** de `exemplos/regras-modelo.txt` para o `regras.md` do Grupo: não repetir número de documento, de cartão nem de passaporte, e confirmar com a pessoa antes de afirmar um dado lido de uma imagem.
4. **Instale o `poppler`** se for ligar `"pdf"` (`pdfinfo`, `pdftotext` e `pdftoppm` no PATH). Sem ele o Grupo é recusado na leitura da configuração.
5. **Ligue a chave** no `.toml` do Grupo, no topo do arquivo, antes de `[ambiente]`:

   ```toml
   anexos = ["imagem", "pdf"]
   ```

   Os tetos têm padrão (`max_anexos`, `anexo_max_bytes`, `max_paginas` e os outros) e estão na [referência de configuração](../referencias/configuracao-de-um-grupo.md).
6. **Sonde:** `python3 exemplos/grupo.py sondar NOME`. Com `anexos` ligado a sonda faz uma segunda consulta, com a marca da sonda (`.atento-anexos-sonda`, que o Tick nunca apaga) na pasta, e exige que a página pública seja negada. **A sonda prova só isso: que o porteiro conhece a marca.** Ela não leva imagem nem PDF com ordem escrita; essa prova foi feita na bancada, com o modelo real e 5 execuções por caminho, e não se repete a cada `ligar`.
7. **Religue** o Grupo: `python3 exemplos/grupo.py religar NOME`. O que chegou enquanto estava parado não é respondido.

Ligar `anexos` editando o `.toml` de um Grupo que já envia, sem passar por 1 e 6, deixa o Grupo sem a prova de que o porteiro conhece a marca.

## O que sai para o modelo

- A imagem da mensagem da pergunta e as da mesma pessoa até `anexos_janela_s` antes dela. A imagem que veio **depois** da pergunta não entra.
- Até `max_anexos` arquivos por consulta, um por Candidata primeiro, o mais novo antes. Cada página de PDF em imagem conta um.
- O pedido diz de qual mensagem veio cada arquivo e para qual Candidata ele vale; o que não foi entregue vem com o motivo (`não chegou`, `grande demais ou sem tamanho`, `tipo não aceito`, `além do limite por consulta`, `tempo esgotado`).
- Anexo sem texto na mensagem **não provoca** a Persona: só conta por citação, como antes.
- Se o malote ainda não baixou um arquivo que o Atento aceitaria (tipo ligado, tamanho dentro do teto), a Candidata espera até `anexo_espera_s` (90 s por padrão, acima do Debounce); passado o prazo, segue sem ele e o pedido diz que não chegou. A resposta pode demorar esse tempo a mais.
- Se a consulta que leva arquivo falhar (o cliente recusa a imagem, o pedido não cabe no argumento, o tempo acaba), o Tick tenta de novo, sem arquivos e com o aviso no pedido, depois de arquivar o agente da primeira. A segunda tentativa conta no teto de consultas e deixa o evento `consulta_repetida_sem_arquivos` na Trilha. O agente da primeira continua vivo depois do tempo (`paseo run` não o encerra): enquanto ele não for arquivado, a marca fica e a página continua negada.
- A consulta que leva arquivo **não abre página**: a frase do pedido tira a abertura e o porteiro nega `WebFetch` enquanto a marca existe na pasta do Grupo.

## O que o Atento guarda e apaga

Não grava o arquivo nem o texto extraído no estado, na Trilha nem no log. A pasta temporária fica no diretório de estado do Grupo, com modo 700, e é apagada ao fim de cada consulta, também em falha. A Trilha registra o motivo de cada anexo omitido (`anexo_omitido`, com o id do anexo e a Candidata, sem conteúdo). A Resposta e o motivo do Silêncio podem trazer trecho do arquivo, com a retenção da Trilha (30 dias por padrão); o que parece cartão ou passaporte sai mascarado da pergunta e do motivo.

## O que a repetição de um dia não reproduz

O `repetir-dia` **não baixa nem entrega arquivo**: o arquivo de hoje não é o do dia. Ele mede os Gatilhos e as decisões só com o texto, e o relato traz isso entre as divergências do Tick. Para medir o efeito de um arquivo, use um Grupo de teste em ensaio.

**Como saber que deu certo:** a sonda termina com `trava ok` depois da segunda consulta; num Grupo de teste em ensaio, uma imagem com uma pergunta gera, no Tick seguinte, um evento `resposta` ou `silencio` na Trilha e deixa vazia a pasta `anexos` do estado do Grupo; um arquivo que não entrou aparece como `anexo_omitido`, com o motivo; uma Resposta que parecia trazer cartão ou passaporte aparece como `recusada`.
