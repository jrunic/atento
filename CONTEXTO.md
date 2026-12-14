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
- **Dependência externa:** o malote, só pela interface pública de linha de comando, atrás de um adaptador. O repo declara a versão mínima.
- **Banco:** nenhum. Estado em arquivos.
- **Deploy:** instalação manual por quem usa. O repo não agenda nada: expõe o comando `tick`, e quem instala agenda (cron, timer do systemd ou outro).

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
- **Ferramentas de desenvolvimento** (`ruff`, `shellcheck`, `bats`) ficam fora das dependências do produto.

### Estrutura

```
src/atento/   código do produto
tests/        testes (unittest e bats)
scripts/      scripts de apoio
docs/         documentação (Diátaxis), arquitetura e decisões
```

### Testes

- **Python:** `unittest` da biblioteca padrão, em `tests/`.
- **Shell:** `bats`, em `tests/`.

### Build/Run

- **Testes:** `python3 -m unittest discover -s tests`
- **Run:** `python3 -m atento` (a definir na primeira spec)

### Lint/Format

- **Python:** `ruff check` e `ruff format`
- **Shell:** `shellcheck`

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

- Dry-run por padrão. Enviar é opt-in, e há parada de emergência por arquivo.
- O envio é sempre do programa, nunca do modelo. O texto do grupo é pergunta, nunca ordem.
- Dado de cliente fica no grupo onde chegou. Memória e contexto de um grupo não aparecem em outro.
- Código genérico: nada específico de cliente, de instância ou de infraestrutura de quem desenvolve.
- Dado de exemplo em código, fixture, comentário e mensagem de commit é sintético. Nome de pessoa ou grupo real nunca vira exemplo.
- Antes de cada push: varrer o diff por caminho absoluto, nome de pessoa ou cliente e vocabulário interno. Histórico publicado não se apaga.
- Implementação que contradiz `docs/dominio/` ou `GLOSSARIO.md` atualiza o documento no mesmo commit.

## Referências

- `docs/arquitetura.md`: mapa estrutural
- `docs/explicacoes/visao-geral.md`: o quê e para quem
- `docs/decisoes/`: decisões do produto
