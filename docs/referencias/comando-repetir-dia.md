---
id: 202612181210
projeto: atento
tipo: referencia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Referência do comando repetir-dia do atento — argumentos, opções, código de saída e o que lê e escreve
tags: [referencia, repetir-dia, cli]
---

# Comando `repetir-dia`

```
python3 -m atento repetir-dia ARQUIVO --dia AAAA-MM-DD [opções]
```

`ARQUIVO` é o arquivo de configuração de **um** Grupo, no formato de [configuração de um Grupo](configuracao-de-um-grupo.md). Para repetir vários Grupos ou vários dias, chame o comando em laço.

| Opção | Efeito |
|---|---|
| `--dia AAAA-MM-DD` | O dia a repetir, de 24 horas, no fuso do Grupo. Obrigatória. |
| `--alternativa ARQUIVO` | Configuração alternativa do mesmo Grupo, aplicada ao mesmo dia, com as divergências. |
| `--sem-modelo` | Só os Gatilhos e as Candidatas: não chama o Paseo nem lê os participantes. |
| `--fuso HORAS` | Diferença para UTC, em horas. Padrão: o `fuso_horas` do Grupo. |
| `--passo MINUTOS` | Minutos entre um passo e o seguinte. Padrão: 1, o intervalo típico do Tick. |
| `--json` | O relato em JSON, em vez do texto. |

## O que a alternativa pode mudar

`gatilhos`, `continuacao_min`, `nome_regex`, `debounce_s`, `max_idade_min`, `janela_min`, `max_msgs`, `max_candidatas_por_lote` e `modelo`. Qualquer outra chave que difira da configuração base recusa a repetição, com o nome da chave.

## O que lê e o que escreve

- **Lê** do malote: a conferência de que a conversa é o Grupo do endereço configurado, as mensagens do dia (e da hora anterior, para a Janela do primeiro passo) por intervalo de datas, e, com o modelo, os participantes.
- **Chama** o Paseo só com o modelo: a listagem de workspaces (o workspace do Grupo tem de ser a `pasta` dele), uma consulta por passo com Candidata e o arquivamento do agente descartável, que leva o rótulo `atento-repeticao`.
- **Escreve** só no terminal. Nada em arquivo, nem no diretório de estado.
- **Não** pede Envio, não confere Envio, não lê o Diário de Chegadas nem o estado do Grupo.

## Saída

O relato traz: a identificação da configuração (início do hash do arquivo, das regras e do `CONTEXTO.md`); a cobertura (mensagens lidas, a primeira, a última e as lacunas de mais de 3 horas); as Candidatas, cada uma com a hora, o Gatilho, a Decisão e a Fala de então; as provocações que a Persona respondeu e o Gatilho não apontou; as descartadas pelas guardas; as Respostas por hora; e os totais. Com `--alternativa`, as duas colunas e onde divergem.

## Código de saída

| Código | Quando |
|---|---|
| 0 | O dia foi repetido. |
| 1 | Erro de configuração, alternativa que difere em outra chave, dia sem mensagem no Acervo, Parada de Emergência presente com o modelo, workspace que não é a pasta do Grupo, leitura que não chegou ao fim, ou consulta ao modelo que falhou (o relato sai, com a Candidata sem decisão). |
| 2 | `--passo` inválido. |
