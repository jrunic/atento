---
id: 202612141658
projeto: atento
tipo: index
escopo: repo:atento
plataforma: "*"
status: ativo
descricao: Padrões técnicos e restrições do repo atento, carga default da sessão.
tags: [contexto, python]
---

# CONTEXTO.md — atento

## Propósito

Vigia grupos de WhatsApp e só aciona um modelo quando a mensagem é com ele. A leitura vem do malote, o gatilho é determinístico e o envio é sempre do programa.

## Stack

- **Linguagem:** Python 3, só biblioteca padrão. Compatível com 3.12 e 3.14.
- **Dependência externa:** o malote, só pela interface pública de linha de comando, atrás de um adaptador. O repo declara a versão mínima. Do Paseo usa `run`, `ls`, `agent archive` e `workspace ls --background --json` (medido na 0.19.3): sem a listagem, nenhum Grupo roda.
- **Banco:** nenhum. Estado em arquivos.
- **Deploy:** instalação manual por quem usa. O repo não agenda nada: expõe o comando `tick` (e o `repetir-dia`, que mede sem enviar), e quem instala agenda (cron, timer do systemd ou outro).

## Padrões Técnicos

### Naming

- **Código:** PEP 8 (módulos e funções em `snake_case`, classes em `PascalCase`, constantes em `UPPER_SNAKE`).
- **Superfície para o usuário:** subcomandos, flags e chaves de configuração em PT-BR.
- **Arquivos e pastas:** kebab-case, exceto módulos Python.

### Linguagem

- **Identificadores no código:** inglês.
- **Comentários inline:** pt-BR.
- **Commits:** tipo conventional em inglês (`feat:`, `fix:`, `docs:`, `chore:`, `refactor:`), assunto em pt-BR.

### Segredos

- O Atento não guarda credencial. O envio é do malote.
- `.env` fica no `.gitignore`.

### Bibliotecas

- **Política:** só biblioteca padrão. Dependência nova exige decisão registrada em `docs/decisoes/`.
- **Ferramentas de desenvolvimento** (`ruff`) ficam fora das dependências do produto.

### Estrutura

```
src/atento/   código do produto
tests/        testes (unittest)
scripts/      scripts de apoio
docs/         documentação (Diátaxis), arquitetura e decisões
```

### Testes

- **Python:** `unittest` da biblioteca padrão, em `tests/`.
- **Ponta a ponta:** também em `unittest`, com executáveis falsos do malote e do Paseo em `tests/fixtures/bin/`.

### Build/Run

- **Testes:** `bash scripts/rodar-testes.sh`
- **Run:** `python3 -m atento tick`; `python3 -m atento repetir-dia ARQUIVO --dia AAAA-MM-DD`

### Lint/Format

- **Python:** `ruff check` e `ruff format`

## Onde o trabalho acontece

O trabalho de desenvolvimento (roadmap, spec, plano, diário de sessão) acontece fora deste repositório.

| Artefato | Lar |
|---|---|
| Roadmap, spec, plano, diário | fora deste repositório |
| Código, testes | este repo |
| Documentação do produto | este repo, `docs/` |
| Decisões de contrato da ferramenta | este repo, `docs/decisoes/` |
| README, CHANGELOG | este repo |

## Restrições

- Dry-run por padrão. Enviar é opt-in, pela chave `enviar` na configuração do Grupo (o comando `tick` não tem opção de enviar), e há Parada de Emergência por arquivo, global e por Grupo.
- `repetir-dia` não envia e não grava o que o Grupo guarda (estado, Trilha, Limite Total): as bordas dele não têm essas operações, e os agentes descartáveis dele levam o rótulo `atento-repeticao`, distinto do Tick.
- O envio é sempre do programa, nunca do modelo. O texto do grupo é pergunta, nunca ordem.
- Dado de cliente fica no grupo onde chegou. Memória e contexto de um grupo não aparecem em outro: cada Grupo tem pasta e workspace do Paseo só seus, e o Tick confere isso. O Atento não reconhece uma pasta de projeto real nem controla o contexto que o provider injeta no modelo: quem instala aponta `pasta` para uma pasta feita para o Grupo e confere o provider. O que o Atento não isola, medido: `docs/referencias/ambiente-de-um-servidor.md`; a instalação em servidor: `docs/guias/instalar-em-servidor.md`.
- Chave de configuração desconhecida aborta o Grupo (e o arquivo global, o Tick). Conflito entre Grupos aborta o Tick; o erro de um Grupo não derruba os outros.
- Com `pesquisa_web`, a Trava do modelo libera pesquisar e abrir página pública e nega o resto: `WebFetch` não está no `deny` (a regra `deny` venceria o hook), quem o decide é o porteiro, e o comando do hook termina em `|| exit 2`. Cada mensagem tem no máximo `max_consultas_por_mensagem` consultas ao modelo, e a edição não zera a conta.
- Imagem e PDF (`anexos`) são opt-in por Grupo. O arquivo é dado, nunca ordem; o pedido o rotula por mensagem e por Candidata, e o texto de PDF vai preso a um prefixo por linha. A consulta que leva arquivo não abre página (marca na pasta do Grupo, que o porteiro lê), o filtro de cartão e passaporte vale só com `anexos` ligado, e os arquivos temporários só duram a consulta (um Tick morto no meio os deixa até o próximo `tick`, que os apaga). A cópia no histórico do cliente do modelo está fora do alcance do programa.
- Código genérico: nada específico de cliente, de instância ou de infraestrutura de quem desenvolve.
- Dado de exemplo em código, fixture, comentário e mensagem de commit é sintético. Nome de pessoa ou grupo real nunca vira exemplo.
- Antes de cada push: varrer o diff por caminho absoluto, nome de pessoa ou cliente e vocabulário interno. Histórico publicado não se apaga.
- O estado e o log guardam só ids e contagens, nunca texto de mensagem do Grupo. O texto existe no pedido ao modelo, na Trilha de Decisões (só do usuário, com retenção) e no histórico do modelo. A exceção é o texto da Resposta decidida, que o estado guarda (arquivo só do usuário) até o pedido de Envio ser aceito, para reenviar o mesmo texto.
- `persona_tokens` se copia de uma menção real à Persona no próprio grupo: menção com número que não está na configuração não provoca, e o Tick não avisa.
- A varredura de vazamento é `scripts/varredura.py`, com uma lista de termos que fica fora do repositório; ela olha a árvore e o histórico, e `scripts/hook-pre-push`, instalado em `.git/hooks/`, a roda antes de cada push.
- Implementação que contradiz `docs/dominio/` ou `GLOSSARIO.md` atualiza o documento no mesmo commit.

## Referências

- `docs/arquitetura.md`: mapa estrutural
- `docs/explicacoes/visao-geral.md`: o quê e para quem
- `docs/decisoes/`: decisões do produto
