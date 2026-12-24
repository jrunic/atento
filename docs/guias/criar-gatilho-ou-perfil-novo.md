---
id: 202612241604
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como escolher um Perfil de Disparo e como criar um Gatilho novo por fork, medindo a mudança com a repetição de um dia antes de ligá-la
tags: [guia, personalizacao, gatilho, perfil-de-disparo, fork]
---

# Criar um Gatilho ou um Perfil novo

Nível 3 de [Personalizar o Atento](personalizar-o-atento.md). Dois casos, do mais barato ao mais caro:

- **Um Perfil de Disparo novo**, escolhendo entre os quatro Gatilhos que existem (`marcacao`, `citacao`, `nome`, `continuacao`): é só a chave `gatilhos` do Grupo, sem código. Meça com a repetição de um dia (seção "Medir antes de ligar", abaixo).
- **Um Gatilho novo**: uma regra determinística nova, que diz se uma mensagem é com a Persona. Isso é código, e o caminho é um fork.

Um Gatilho é uma regra barata e sem modelo. Se a regra que você quer precisa entender o sentido da mensagem, ela não é um Gatilho: é o trabalho do modelo, nas regras do Grupo ([Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md)).

## Antes

- **Uma conta no GitHub.** O fork é o primeiro passo; sem conta, fique no nível 1 ou 2.
- Python 3.12 ou posterior e a suíte verde no seu fork antes de mexer: `bash scripts/rodar-testes.sh`.
- Um Grupo em dry-run e um dia dele que você sabe o que deveria acontecer, para medir.

## 1. Fork e clone

Faça o fork do repositório no GitHub, clone o seu e crie um branch. O código do produto fica em `src/atento/`, os testes em `tests/`.

## 2. Onde um Gatilho mora no código

Para um Gatilho **sem parâmetro**, a mudança toca três lugares:

| Lugar | O que decide | Onde |
|---|---|---|
| O reconhecimento | Se a mensagem provoca a Persona, e a precedência entre os Gatilhos (a ordem em que a função testa) | a função `tipo_de_provocacao`, em `src/atento/classificacao.py` |
| A validação da configuração | Quais nomes a chave `gatilhos` aceita | a tupla `GATILHOS`, em `src/atento/configuracao.py` |
| A lista padrão | Quais Gatilhos valem num Grupo que **não** declara `gatilhos` | `GATILHOS_DO_PERFIL`, em `src/atento/classificacao.py`, e o padrão de `gatilhos`, em `src/atento/configuracao.py` |

**Não ponha o Gatilho novo na lista padrão antes de medir.** Quem acrescenta o nome à lista padrão o liga, sozinho, em todo Grupo que não declara `gatilhos`, inclusive nos que já enviam. Deixe-o fora do padrão e ligue-o só nos Grupos que listam `gatilhos` por extenso.

## 3. Um exemplo: o Gatilho `pergunta`

Regra: a mensagem termina em `?`. Primeiro o teste, num arquivo novo em `tests/`, no estilo de `tests/test_perfil.py` (dele vêm `com`, que monta a configuração com a lista `gatilhos`, e `msg`, de `tests/auxiliar.py`). Ele tem de falhar:

```python
def test_a_mensagem_que_termina_em_interrogacao_provoca(self):
    self.assertEqual(tipo_de_provocacao(com("pergunta"), [msg(1, "a1", "vamos quando?", 2)], 0), "pergunta")
```

Rode-o e confirme que falha porque o Gatilho não existe (`None != 'pergunta'`), não por erro de digitação. Depois o reconhecimento, em `tipo_de_provocacao`, **logo antes** da linha `if "continuacao" not in ligados:` (a ordem dos `if` é a precedência; depois dessa linha, o Gatilho novo só valeria com a `continuacao` ligada):

```python
    if "pergunta" in ligados and texto.rstrip().endswith("?"):
        return "pergunta"
```

E a validação: acrescente `"pergunta"` à tupla `GATILHOS` de `configuracao.py`. Rode o teste de novo e depois a suíte inteira. Sem o nome na tupla, a configuração recusa `gatilhos = ["pergunta"]` com "`gatilhos` com valor desconhecido: pergunta".

## 4. Gatilho com parâmetro

Se o Gatilho tem um número ou uma expressão que o dono do Grupo regula (por exemplo, `pergunta_max_chars`), há mais dois lugares:

- **A chave conhecida.** Declare a chave, com o valor padrão, em `PADROES` (`configuracao.py`). Sem isso o Grupo que a usa aborta com "configuração com chave desconhecida: pergunta_max_chars".
- **O que a repetição aceita como alternativa.** Acrescente a chave a `MUDAM`, em `src/atento/alternativa.py`. Sem isso o `repetir-dia` recusa a alternativa que a muda: "a configuração alternativa difere da base em: pergunta_max_chars (só podem mudar: …)".

Documente a chave nova em [Configuração de um Grupo](../referencias/configuracao-de-um-grupo.md).

## 5. Medir antes de ligar

Copie o arquivo do Grupo **para fora do diretório de configuração** (o Tick lê todo `.toml` dali como um Grupo, e a cópia faria o Tick recusar todos), ponha o Gatilho novo na lista `gatilhos` da cópia e repita um dia. Rode de dentro do fork, com as variáveis do malote no ambiente:

```bash
mkdir -p ~/medicao
cp ~/.config/atento/meu-grupo.toml ~/medicao/meu-grupo.toml
cp ~/medicao/meu-grupo.toml ~/medicao/perfil-novo.toml   # edite a lista gatilhos desta cópia
PYTHONPATH=src python3 -m atento repetir-dia ~/medicao/meu-grupo.toml --dia 2026-12-14 --sem-modelo --alternativa ~/medicao/perfil-novo.toml
```

No relato, procure "Candidatas só na alternativa": são as mensagens que o Perfil novo passa a apontar, com a hora e o Gatilho. Confira se são as que você queria e se não apontou mensagens demais. Tire `--sem-modelo` para ver as Decisões do modelo (uma consulta por Candidata). Como ler o relato e o que a repetição não reproduz: [Repetir um dia](repetir-um-dia.md). Só depois de medir, liste o Gatilho em `gatilhos` do Grupo que vai usá-lo.

## 6. Rodar o fork na instalação

A instalação roda o código do clone em `~/atento`: o wrapper do Tick faz `cd ~/atento`. Para o Grupo usar o Gatilho novo, esse clone tem de ser o seu fork. Em ordem, e sem pôr o Gatilho em `gatilhos` antes do passo 4:

1. `git -C ~/atento remote add meu-fork <url-do-seu-fork>` e `git -C ~/atento fetch meu-fork`.
2. Marque uma versão no fork e faça `git -C ~/atento checkout <versão>`: a instalação roda uma versão marcada ([Clonar numa versão marcada](instalar-em-servidor.md#1-clonar-numa-versão-marcada)).
3. Rode a suíte no Python do servidor ([Rodar a suíte](instalar-em-servidor.md#2-rodar-a-suíte-no-python-do-servidor)).
4. Com o Grupo em dry-run, rode um Tick e confira que sai com 0. Só então ponha o Gatilho novo em `gatilhos` de um Grupo.

Para voltar, tire o Gatilho de `gatilhos` e faça `git -C ~/atento checkout <versão anterior>`. Com o Gatilho listado e o código antigo, o Grupo aborta em todo Tick ("`gatilhos` com valor desconhecido").

## 7. Mensagem agendada por data não é Gatilho

Um aviso por data (por exemplo, um resumo do dia) não é provocação: ninguém chamou a Persona. Fica **fora do Atento**, como um programa próprio que escreve com o modelo e envia pelo malote com o Envio idempotente. O modelo nunca envia: quem envia é o programa.

## 8. Entregar

Mantenha o fork atualizado com o repositório original, rode a suíte antes de cada mudança e documente a chave ou o Gatilho novo. Se a mudança serve a mais gente, abra um pull request.

**Como saber que deu certo:** o teste do Gatilho falhou antes e passa depois, a suíte inteira passa, e o relato do `repetir-dia` com `--alternativa` mostra "Candidatas só na alternativa" com as mensagens que o Gatilho novo aponta e "Nada foi enviado".
