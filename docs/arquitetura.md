---
id: 202612141658
projeto: atento
tipo: arquitetura
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Mapa estrutural do repo atento. Carga sob demanda.
tags: [arquitetura, python]
---

# Arquitetura: atento

Mapa fino: diz o que existe e onde, e aponta para `explicacoes/`. Explicação de design vive lá.

## Visão geral

```
atento/
├── README.md
├── CONTEXTO.md        padrões técnicos e restrições
├── src/atento/        código do produto
├── tests/             testes (unittest), com executáveis falsos em tests/fixtures/bin/
├── scripts/           rodar-testes.sh e varredura.py
├── exemplos/          configuração de exemplo, com valores sintéticos
└── docs/
    ├── arquitetura.md
    ├── decisoes/
    ├── dominio/
    └── {tutoriais,guias,referencias,explicacoes}/
```

## Módulos principais

| Módulo | Responsabilidade |
|---|---|
| `classificacao` | Gatilhos: por que uma mensagem provoca a Persona. Puro. |
| `plano` | Lote, Janela, validação da Decisão e pedido ao modelo. Puro. |
| `envio` | Envio: identificador, Limite do Grupo, ordem das guardas e retenção. Puro. |
| `grupos` | Vários Grupos: conflitos entre eles, conferência do workspace e o percurso isolado. |
| `limite_total` | O Limite Total: contador compartilhado e trava de arquivo. |
| `tick` | Um Tick, por Bordas injetáveis: leitura, avaliação, Parada, Envio e confirmação. |
| `bordas` | Malote (Diário, janela, Envio e estado do Envio), Paseo (modelo) e arquivos da Parada, por subprocesso. |
| `estado` | Estado do Grupo em disco, só do usuário, sem texto de mensagem, e os caminhos da Parada. |
| `configuracao` | Leitura do TOML dos Grupos e do arquivo global. |
| `trilha` | Trilha de Decisões e a retenção dela. |
| `cli` | `python3 -m atento tick`. |

## Estado atual

Ciclo 3 em desenvolvimento: vários Grupos, Perfil de Disparo e Limite Total.
