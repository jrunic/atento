---
id: 202612241605
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como agendar o Tick do Atento com cron, com timer do systemd ou com o castor, quem dá a Trava de execução e o teto de tempo em cada um, e como ver se está vivo e tirar da agenda
tags: [guia, agendamento, cron, systemd, castor]
---

# Agendar o Tick

O Atento não agenda e não impede dois Ticks ao mesmo tempo: dois Ticks juntos gravam o mesmo estado, e o segundo arquiva o agente do primeiro. Quem agenda traz duas coisas, e a escolha do agendador é a escolha de quem as dá:

- a **Trava de execução**, que impede a segunda execução de rodar enquanto a primeira não terminou;
- o **teto de tempo**, que mata um Tick preso e solta a Trava de execução. Sem teto, um Tick preso segura a Trava de execução para sempre e o Atento para de responder sem aviso.

| Agendador | Trava de execução | Teto de tempo |
|---|---|---|
| cron | `flock -n` na frente do comando | `timeout` na frente do comando |
| timer do systemd | a unidade `oneshot` não reinicia enquanto está ativa | `TimeoutStartSec` na unidade |
| castor | a trava de arquivo da rotina | `teto_em_segundos` da rotina |

Os comandos abaixo chamam o wrapper do Tick do guia [Instalar o Atento em um servidor](instalar-em-servidor.md#5-o-wrapper-do-tick), que entrega a chave do malote ao Tick. Rode tudo no usuário que roda o Tick.

## O teto e o intervalo

O teto é maior que a soma dos `prazo_total_s` de todos os Grupos, e o intervalo é maior que o teto. Assim uma execução termina, ou é morta, antes de a próxima começar. Com um Grupo de `prazo_total_s = 100`: teto de 110 segundos e intervalo de 2 minutos, que são os números dos três agendadores abaixo. Cada Grupo a mais soma o prazo dele ao teto. Medido: um Tick sem Candidata leva segundos, e com Candidata, uns 10 a 15 segundos (veja [O ambiente de um servidor](../referencias/ambiente-de-um-servidor.md#intervalo-teto-e-prazo_total_s)).

## cron

Crie antes a pasta de estado, que guarda o arquivo da Trava de execução e o registro: `mkdir -p ~/.local/state/atento`. Depois, no `crontab -e`:

```
*/2 * * * * flock -n "$HOME/.local/state/atento/tick.lock" timeout 110 "$HOME/.local/bin/atento-tick" >> "$HOME/.local/state/atento/tick.log" 2>&1
```

O `flock -n` faz a segunda execução desistir na hora, sem rodar nada. O `timeout 110` mata o Tick que passa do teto, e a Trava de execução solta junto. A saída e os erros vão para o `tick.log`.

- **Ver se está viva:** `crontab -l` mostra a linha, e `ls -l ~/.local/state/atento/<nome-do-grupo>/estado.json` mostra a hora do último Tick que terminou bem (o arquivo é regravado a cada um).
- **Tirar da agenda:** apague a linha no `crontab -e`.

## Timer do systemd

Duas unidades de usuário, em `~/.config/systemd/user/`. O serviço, `atento-tick.service`:

```ini
[Unit]
Description=Tick do Atento

[Service]
Type=oneshot
ExecStart=%h/.local/bin/atento-tick
TimeoutStartSec=110
```

E o timer, `atento-tick.timer`:

```ini
[Unit]
Description=Tick do Atento a cada 2 minutos

[Timer]
OnBootSec=2min
OnUnitActiveSec=2min
AccuracySec=1s

[Install]
WantedBy=timers.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now atento-tick.timer
loginctl enable-linger "$USER"
```

O `loginctl enable-linger` mantém o timer de usuário rodando com a sessão fechada; sem ele, o timer só roda enquanto você está logado. Medido: um serviço `oneshot` mais lento que o intervalo do timer não é reiniciado enquanto roda (4 inícios, nenhuma sobreposição em 28 segundos), e o `TimeoutStartSec` mata o que passa do teto.

- **Ver se está viva:** `systemctl --user list-timers atento-tick.timer` mostra o último e o próximo disparo; `journalctl --user -u atento-tick.service` mostra a saída de cada Tick.
- **Conferir a unidade:** `systemd-analyze verify --user --recursive-errors=no atento-tick.service atento-tick.timer`. Sem `--recursive-errors=no`, uma chave com erro de digitação passa sem reprovar.
- **Tirar da agenda:** `systemctl --user disable --now atento-tick.timer`.

## castor

O [castor](https://github.com/jrunic/castor) agenda a rotina no cron do usuário com trava de arquivo e teto por rotina, e guarda a saída de cada execução. Ele pede mais do que uma linha de cron:

- o castor instalado como cliente, no usuário que roda o Tick;
- a rotina declarada no cadastro da máquina principal (comando do wrapper, `quando` de 2 em 2 minutos, `teto_em_segundos` de 110) e entregue à cliente **antes** do `agendar`;
- depois, na cliente: `castor rotina agendar <nome-da-rotina> --maquina <nome-da-maquina>`.

O cadastro, a entrega e os comandos estão na referência do castor ([rotina](https://github.com/jrunic/castor/blob/main/docs/referencias/rotina.md)). O castor não tem verbo para tirar a rotina da agenda: apague, no `crontab -e`, a linha marcada com `# castor:<nome-da-rotina>`.

- **Ver se está viva:** `castor rotina listar` e o registro da rotina, que o castor guarda no estado do usuário.

## Parar

Para parar sem tirar da agenda, use a Parada de Emergência: [Parar o Atento](parar-o-atento.md). O agendador segue disparando o Tick, que sai com 0 sem ler o malote nem chamar o modelo.

## Como a falha aparece

O Tick que falha sai com código diferente de 0; o registro do agendador (o `tick.log`, o `journalctl` ou o registro do castor) é onde isso aparece. Nenhum dos três avisa ninguém sozinho. Decida quem lê o registro e com que frequência; um aviso automático é do sistema de logs do servidor.

**Como saber que deu certo:** o agendador lista o Tick (a linha no `crontab -l`, o timer em `list-timers` ou a rotina em `castor rotina listar`), e depois de dois intervalos o `estado.json` de cada Grupo tem hora recente. Para provar a Trava de execução, rode duas execuções ao mesmo tempo: só uma pode chamar o malote.
