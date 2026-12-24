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

Nível 1 de [Personalizar o Atento](personalizar-o-atento.md): tudo aqui é arquivo de texto, sem código. Vale para um Grupo que já foi instalado e que está em dry-run ou enviando.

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
- **`nome_regex` reconhece o nome da Persona com e sem acento.** Quem escreve no celular costuma omitir o acento. Para uma Persona chamada "Ágata", a expressão é `(?i)\b[áa]gata\b`. Teste as duas grafias antes de confiar:

```bash
python3 -c "import re; r = r'(?i)\b[áa]gata\b'; print(bool(re.search(r, 'Ágata, que horas são?')), bool(re.search(r, 'agata, que horas?')))"
```

Esperado: `True True`.

## 3. Mudar o Perfil e os limites

- O **Perfil de Disparo** é a chave `gatilhos`: a lista dos Gatilhos que valem neste Grupo, entre `marcacao`, `citacao`, `nome` e `continuacao`. Sem a chave, valem os quatro.
- O **Limite do Grupo** é `max_respostas_hora`. O **Limite Total**, somando todos os Grupos que enviam, é `max_respostas_hora_total` no `atento.toml`. Detalhes em [Arquivo global: Limite Total](../referencias/configuracao-de-um-grupo.md#arquivo-global-limite-total).
- Mudar `debounce_s`, `max_idade_min`, `janela_min` ou `max_candidatas_por_lote` muda quantas mensagens viram Candidata e quantas vão ao modelo.

## 4. Ver o efeito sem enviar

Espere o próximo Tick e leia a Trilha de Decisões do Grupo, que fica na pasta de estado dele:

```bash
tail -n 5 ~/.local/state/atento/<nome-do-grupo>/decisoes.jsonl
```

Cada linha é uma decisão: a resposta que a Persona teria dado, ou o silêncio, com o motivo. A Trilha guarda texto de terceiros e é só sua: não a copie para fora do servidor.

## 5. Medir antes de ligar a mudança

Para mudar Gatilhos ou tempos, não espere o dia seguinte: repita um dia que já aconteceu com o Perfil novo e compare com o antigo, como diz [Repetir um dia](repetir-um-dia.md#medir-um-perfil-novo). A repetição **não** reproduz o texto de uma mensagem como era na hora, nem corta pelo Limite do Grupo, nem repete uma consulta que falhou: a lista completa está em [O que a repetição não reproduz](repetir-um-dia.md#o-que-a-repetição-não-reproduz). Use-a para decidir entre dois Perfis, não como previsão exata.

**Como saber que deu certo:** depois de mudar a regra, o próximo Tick que tratar uma Candidata grava na Trilha de Decisões uma Resposta proposta que já reflete a regra nova. Se a Trilha não trouxer linha nova, confira, nesta ordem, se a Persona foi chamada pelo nome (o Gatilho `nome` e o acento), se a mensagem passou da idade máxima e se o Grupo está parado.
