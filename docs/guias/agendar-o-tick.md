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

O teto é maior que a soma dos `prazo_total_s` de todos os Grupos, e o intervalo é maior que o teto. Assim uma execução termina, ou é morta, antes de a próxima começar. Com um Grupo de `prazo_total_s = 100`: teto de 110 segundos e intervalo de 2 minutos, que são os números dos três agendadores abaixo. Cada Grupo a mais soma o prazo dele ao teto. Com dois Grupos de 100 s: teto de 210 segundos e intervalo de 4 minutos. Para mudar, no cron troque o `timeout` e o `*/2`; no timer, o `TimeoutStartSec` do serviço e o `OnUnitActiveSec` do timer; no castor, o `teto_em_segundos` e o `quando` da rotina. O teto é o pior caso, não o tempo típico: o tempo medido de um Tick, sem e com Candidata, está em [O ambiente de um servidor](../referencias/ambiente-de-um-servidor.md#intervalo-teto-e-prazo_total_s).

## cron

Crie antes a pasta de estado, que guarda o arquivo da Trava de execução e o registro: `mkdir -p ~/.local/state/atento`. Depois, no `crontab -e`:

```
*/2 * * * * flock -n "$HOME/.local/state/atento/tick.lock" timeout 110 "$HOME/.local/bin/atento-tick" >> "$HOME/.local/state/atento/tick.log" 2>&1
```

O `flock -n` faz a segunda execução desistir na hora, sem rodar nada. O `timeout 110` mata o Tick que passa do teto, e a Trava de execução solta junto. A saída e os erros vão para o `tick.log`.

O `timeout` mata o Tick **sem deixar nada no `tick.log`**: o corte pelo teto é silencioso no cron, e um Tick sem Candidata também não escreve nada. Quem mostra que o Tick está vivo é o `ultimo_tick_ok_ms` (seção "Ver se está viva", abaixo).

- **Ver se está viva:** `crontab -l` mostra a linha, e o `ultimo_tick_ok_ms` mostra o último Tick que terminou bem.
- **Tirar da agenda**, sem abrir um editor (um agente consegue rodar): `crontab -l > ~/crontab.antes`, depois `grep -v 'atento-tick' ~/crontab.antes > ~/crontab.novo`, confira o conteúdo de `~/crontab.novo` e só então `crontab ~/crontab.novo`.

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
- **Conferir a unidade** (a sessão precisa da variável de runtime, que falta em sessão aberta por `su` ou por um agente: `export XDG_RUNTIME_DIR=/run/user/$(id -u)`): `systemd-analyze verify --user --recursive-errors=no atento-tick.service atento-tick.timer`. Sem `--recursive-errors=no`, uma chave com erro de digitação passa sem reprovar, e o `verify` reprova enquanto o wrapper não existir no caminho do `ExecStart`.
- **Tirar da agenda:** `systemctl --user disable --now atento-tick.timer`.

## castor

O [castor](https://github.com/jrunic/castor) agenda a rotina no cron do usuário com trava de arquivo e teto por rotina, e guarda a saída de cada execução. Ele pede mais do que uma linha de cron:

- o castor instalado como cliente, no usuário que roda o Tick;
- a rotina declarada no cadastro da máquina principal (comando do wrapper, `quando` de 2 em 2 minutos, `teto_em_segundos` de 110) e entregue à cliente **antes** do `agendar`;
- depois, na cliente: `castor rotina agendar <nome-da-rotina> --maquina <nome-da-maquina>`.

O cadastro, a entrega e os comandos estão na referência do castor ([rotina](https://github.com/jrunic/castor/blob/main/docs/referencias/rotina.md)). O castor não tem verbo para tirar a rotina da agenda: tire do crontab a linha marcada com `# castor:<nome-da-rotina>`, do mesmo jeito do cron acima (com `grep -v '# castor:<nome-da-rotina>'`).

- **Ver se está viva:** `castor rotina listar`, o registro da rotina, que o castor guarda no estado do usuário, e o `ultimo_tick_ok_ms`.

## Ver se está viva

Os três agendadores têm a própria listagem, mas o que prova que o **Atento** terminou um Tick bem é o `ultimo_tick_ok_ms` do `estado.json` do Grupo. A hora do arquivo não serve: ele também é regravado quando a consulta falha e sob a Parada de Emergência.

```bash
python3 -c "import json, sys, time; e = json.load(open(sys.argv[1])); print(round(time.time() - e['ultimo_tick_ok_ms'] / 1000), 'segundos desde o último Tick que terminou bem')" ~/.local/state/atento/<nome-do-grupo>/estado.json
```

Esperado: um número menor que o intervalo mais o teto. Número que cresce sem parar é Tick que não termina bem: olhe o registro do agendador.

## Parar

Para parar sem tirar da agenda, use a Parada de Emergência: [Parar o Atento](parar-o-atento.md). O agendador segue disparando o Tick, que sai com 0 sem ler o malote nem chamar o modelo.

## Como a falha aparece

O Tick que falha sai com código diferente de 0; o registro do agendador (o `tick.log`, o `journalctl` ou o registro do castor) é onde isso aparece. O cron e o timer não avisam ninguém sozinhos. O castor avisa por e-mail quando a rotina falha, **se** a cliente tem a configuração `aviso` (veja a referência dele); sem ela, também não avisa. Decida quem lê o registro e com que frequência; um aviso automático nos outros dois é do sistema de logs do servidor.

**Como saber que deu certo:** o agendador lista o Tick (a linha no `crontab -l`, o timer em `list-timers` ou a rotina em `castor rotina listar`), e depois de dois intervalos o `ultimo_tick_ok_ms` de cada Grupo é recente. Para provar a Trava de execução do cron sem chamar o Atento, segure a Trava de execução e tente tomá-la de novo: `flock -n ~/.local/state/atento/tick.lock sleep 5 &` e, em seguida, `flock -n ~/.local/state/atento/tick.lock true; echo $?`. Esperado: `1` (a Trava de execução está tomada).
