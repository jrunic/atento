---
id: 202612162200
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como parar o atento com a Parada de Emergência, como religar e o que a parada não alcança
tags: [guia, parada-de-emergencia]
---

# Parar o Atento

A Parada de Emergência é um arquivo. Presente, o Tick sai com código 0 sem ler o malote, sem chamar o modelo e sem pedir Envio.

## Parar

- **Todos os Grupos:** crie um arquivo chamado `PARAR` na pasta de estado do Atento (`$XDG_STATE_HOME/atento/`, ou `~/.local/state/atento/`; com `ATENTO_HOME`, `$ATENTO_HOME/estado/`).
- **Um Grupo:** crie `PARAR` dentro da pasta de estado dele (`<pasta de estado>/<nome do Grupo>/`).

```bash
mkdir -p ~/.local/state/atento
touch ~/.local/state/atento/PARAR
```

Com `PARAR` global, o Tick imprime `parado=emergencia` uma vez e todos os Grupos ficam parados. Com `PARAR` de um Grupo, só aquele para e imprime `parado=emergencia grupo=<nome>`; os outros Grupos seguem normalmente. O Atento confere o arquivo no início do Tick, antes de consultar o modelo e antes de cada Envio, então vale mesmo num Tick que já está rodando. Vale também com o envio desligado.

## Religar

Apague o arquivo. A retomada é por Grupo: o primeiro Tick sem parada daquele Grupo recomeça do presente: o que chegou antes dele não é avaliado, e as Respostas já decididas e ainda sem pedido de Envio são descartadas. A Trilha registra cada descarte com o motivo `retomada da parada`.

## O que a parada não alcança

- Um Envio que o malote já aceitou e mantém pendente pode sair depois da parada. O Atento não cancela Envio: confira a fila do malote.
- Um Tick que já passou pela última conferência do arquivo termina o Envio que estava pedindo.
- Se o arquivo não puder ser lido (permissão, caminho que não é pasta), o Atento trata como parada.
