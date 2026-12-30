---
id: 202612181200
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como repetir um dia passado de um Grupo para medir o que o Atento decidiria, ou o que um Perfil de Disparo novo mudaria, sem enviar nada
tags: [guia, repetir-dia, perfil-de-disparo, medicao]
---

# Repetir um dia

`repetir-dia` lê um dia passado do Grupo no malote e anda por ele, minuto a minuto, com a mesma lógica do Tick: Gatilhos, Debounce, idade máxima, teto do Lote, Janela, consulta ao modelo e validação. Mostra o que o Atento teria decidido. **Não envia e não grava nada**: nem o estado do Grupo, nem a Trilha de Decisões, nem o contador do Limite Total. Pode rodar com o Atento em produção e com o envio ligado.

Use para medir uma mudança de Perfil de Disparo antes de ligá-la.

## Antes

- O dia a repetir está inteiro no Acervo que a sua chave do malote alcança. O relato diz quantas mensagens leu e onde o dia fica mais de 3 horas sem mensagem; dia sem nenhuma mensagem é recusado.
- O arquivo de configuração do Grupo, no formato de [configuração de um Grupo](../referencias/configuracao-de-um-grupo.md), com `pasta`, `regras` e `workspace` como no Tick.
- Rode de dentro do clone do Atento, com as variáveis do malote no ambiente (o produto não é instalado como pacote, por isso o `PYTHONPATH=src`).
- Sem a Parada de Emergência: com ela, a repetição não consulta o modelo (a opção `--sem-modelo` continua valendo).

## Ver os Gatilhos de um dia, sem custo

```bash
PYTHONPATH=src python3 -m atento repetir-dia ~/.config/atento/meu-grupo.toml --dia 2026-12-14 --sem-modelo
```

Mostra as Candidatas do dia e o Gatilho de cada uma, as provocações que a Persona respondeu na época e o Gatilho não apontou, e o que as guardas descartaram. Não chama o Paseo nem lê os participantes: roda na hora, em qualquer máquina com acesso ao malote.

## Ver as Decisões do modelo

```bash
PYTHONPATH=src python3 -m atento repetir-dia ~/.config/atento/meu-grupo.toml --dia 2026-12-14
```

Consulta o modelo uma vez por passo que tem Candidata, e diz antes quantas consultas faz (cerca de 11 segundos cada). Cada Candidata mostra se o modelo responderia ou calaria. Compare com a **Fala de então**: a fala da Persona até 2 minutos depois da mensagem, o que ela fez na época.

## Medir um Perfil novo

Copie o arquivo do Grupo **para fora do diretório de configuração** (por exemplo, `~/medicao/`): o Tick lê todo `.toml` dali como um Grupo, e a cópia repetiria o `nome`, o `endereco` e a `pasta` do original, o que faz o Tick recusar todos os Grupos. Mude só o Perfil (por exemplo, `gatilhos`) e passe a cópia, com o caminho dos dois arquivos:

```bash
PYTHONPATH=src python3 -m atento repetir-dia ~/medicao/meu-grupo.toml --dia 2026-12-14 --alternativa ~/medicao/perfil-novo.toml
```

O dia é lido uma vez e aplicado às duas configurações. O relato traz as duas colunas e onde elas divergem: Candidatas que só uma aponta, Gatilhos que diferem e Decisões que diferem. A alternativa só pode mudar o Perfil e os parâmetros dele, a Janela, o teto do Lote, a idade máxima, o Debounce e o modelo; qualquer outra diferença é recusada com o nome da chave.

## Como ler o relato

- **Candidatas:** as mensagens que o Gatilho apontou e passaram nas guardas, com a hora, o Gatilho e a Decisão.
- **Provocações que o Gatilho não apontou:** a Persona respondeu na época e nenhum Gatilho do Perfil as viu. É o que um Perfil perde.
- **Descartadas pelas guardas:** apontadas e cortadas (idade máxima, teto do Lote), com o motivo.
- **Respostas por hora:** as horas em que as Respostas decididas passariam do Limite do Grupo. Nada é cortado.
- **Configuração:** o início do hash do arquivo do Grupo, das regras e do `CONTEXTO.md` do Workspace. Para comparar duas repetições, congele os três arquivos e confira que os hashes são os mesmos.

## O que a repetição não reproduz

- **O texto vale o de hoje.** Uma mensagem editada depois do dia aparece com o texto editado.
- **A ordem é a de ocorrência**, não a de chegada ao Acervo: o que chegou muito depois de acontecer (importação, reenvio) não se distingue.
- **Os Limites não cortam.** O Tick com o envio ligado corta Candidatas pelo Limite do Grupo e pelo Limite Total antes de consultar; a repetição só marca as horas.
- **Consulta que falha não é repetida.** A Candidata fica sem decisão, com o motivo, e o código de saída é diferente de 0.
- **A Janela do modelo não leva a fala da Persona posterior à Candidata**, que no dia real ainda não existia.
- **As regras e o contexto são os de hoje**, não os da data repetida.
- **Os anexos não se reproduzem.** A repetição não baixa nem entrega imagem ou PDF (o arquivo de hoje não é o do dia): ela mede os Gatilhos e as decisões só com o texto. Veja [Ligar imagem e PDF em um Grupo](ligar-anexos-em-um-grupo.md).
- **A decisão do modelo varia entre chamadas.** Para medir um Perfil, compare o Gatilho (exato) e use a Decisão como tendência.

## Se a consulta ao modelo falha

A repetição segue o dia. A Candidata fica "sem decisão" com o motivo (só o tipo do erro, nunca o texto do Grupo), e o comando sai com código diferente de 0. O texto das mensagens aparece só no terminal de quem roda; não vai ao log.

Os agentes descartáveis da repetição levam um rótulo próprio (`atento-repeticao`): o arquivamento do Tick não os encerra, e o da repetição não toca nos do Tick.
