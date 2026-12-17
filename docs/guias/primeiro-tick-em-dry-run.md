---
id: 202612141901
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como rodar o primeiro Tick do atento em dry-run e conferir o que a Persona teria respondido
tags: [guia, dry-run]
---

# Primeiro Tick em dry-run

O dry-run decide e registra. Não envia nada. O envio só liga com `enviar = true` na configuração do Grupo, e esta configuração de exemplo o deixa desligado.

## Antes

- Python 3.12 ou superior.
- O malote, versão 0.45.0 ou superior, com acesso ao acervo que contém o Grupo.
- O Paseo, com um workspace para o Grupo e uma pasta com `CONTEXTO.md` e as regras da Persona.

## Passos

1. Crie o diretório de configuração e copie o exemplo:

   ```bash
   mkdir -p ~/.config/atento
   cp exemplos/grupo.toml ~/.config/atento/meu-grupo.toml
   ```

2. Edite o arquivo. As chaves obrigatórias estão em `docs/referencias/configuracao-de-um-grupo.md`.

3. Rode o Tick:

   ```bash
   PYTHONPATH=src python3 -m atento tick
   ```

4. Leia o resultado. Tick sem nada a avaliar não escreve nada e sai com 0. Quando há Candidata, sai uma linha com contagens, sem texto. Erro sai com código 1 e o motivo no erro padrão.

5. Veja o que a Persona teria respondido na Trilha de Decisões, em `decisoes.jsonl`, na pasta de estado do Grupo.

## Agendar

O Atento não agenda e **não trava dois Ticks ao mesmo tempo**. Dois Ticks juntos gravam o mesmo estado e o segundo arquiva o agente do primeiro. Quem agenda põe a trava na frente do comando, por exemplo no cron:

```
* * * * * flock -n /tmp/atento.lock python3 -m atento tick
```

O timer do systemd já não inicia a unidade que ainda está rodando. O prazo total do Tick (`prazo_total_s`, 100 s por padrão) deve ser menor que o intervalo.

## Parar

Para parar, tire o `tick` do agendador, ou crie o arquivo da Parada de Emergência (veja `parar-o-atento.md`). Para desligar o envio de um Grupo, tire `enviar = true` da configuração dele.
