---
id: 202612231100
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Como instalar o atento num servidor em dry-run, agendar o Tick com trava, saber quando ele falha e parar
tags: [guia, instalacao, servidor, dry-run]
---

# Instalar o Atento em um servidor

Instalação em dry-run: o Tick lê o malote e decide, mas nada é enviado (`enviar = false`). Ligar o envio é outro passo, depois de conferir a Trilha, e se faz pelo comando `ligar`, que roda a sonda ([Acrescentar um Grupo](acrescentar-um-grupo.md#7-ligar-o-envio)).

## Antes de começar

- Python 3.12 ou mais novo.
- O Paseo, com `paseo workspace ls --background --json` respondendo (o Atento usa essa listagem a cada Tick).
- O malote do servidor, com a Conversa do Grupo no Acervo.
- Um usuário só para o Atento, com o agendador dele. O que o modelo alcança é o que esse usuário alcança: leia [o que o Atento não isola](../referencias/ambiente-de-um-servidor.md) antes de escolher o usuário.

## 1. Clonar numa versão marcada

```bash
git clone --branch <versão> --depth 1 https://github.com/jrunic/atento ~/atento
git -C ~/atento rev-parse HEAD
```

Confira o commit com o que a versão publica. Não instale de `main`.

## 2. Rodar a suíte no Python do servidor

```bash
cd ~/atento && PYTHONPATH=src python3 -m unittest discover -s tests
```

Espere `OK` e nenhum teste pulado. Só siga se for assim.

## 3. Criar a pasta do Grupo

A pasta do Grupo fica fora de repositório git. O cliente do modelo guarda a memória pela raiz do repositório quando a pasta está dentro de um, e duas pastas no mesmo repositório dividiriam a memória.

```bash
install -d -m 700 ~/grupos/<nome-do-grupo>
git -C ~/grupos/<nome-do-grupo> rev-parse
```

O segundo comando tem de **falhar**. Se imprimir um caminho, a pasta está dentro de um repositório: mude de lugar.

Ponha na pasta o `CONTEXTO.md` e o arquivo de regras da Persona. Crie o workspace do Paseo apontando para ela:

```bash
paseo workspace create --path ~/grupos/<nome-do-grupo> --isolation local --title <nome-do-grupo> --background --json
```

Guarde o `workspaceId` que ele devolve: vai na configuração.

## 4. Configurar o Grupo

Um arquivo em `~/.config/atento/<nome-do-grupo>.toml`. Chaves em [Configuração de um Grupo](../referencias/configuracao-de-um-grupo.md). Para o dry-run:

- `modelo` é obrigatório: sem ele o provider usa o padrão dele, que costuma ser o mais barato.
- `enviar = false`, e sem `configuracao_envio`.
- `nome_regex` casa o nome da Persona **com e sem acento**: quem escreve no celular costuma omitir o acento. Para uma Persona chamada "Ágata", use `nome_regex = '(?i)\b[áa]gata\b'`, entre aspas **simples** (entre aspas duplas o `\b` vira outro caractere e a expressão nunca casa). Teste a expressão lida do arquivo, com as duas grafias, como em [Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md#2-mudar-chaves-do-grupo).
- `workspace` é o id do passo 3, e `pasta` é a pasta do passo 3.

Confira a configuração sem chamar nada:

```bash
cd ~/atento && PYTHONPATH=src python3 -c "from atento.configuracao import carregar_configuracao as c; c('$HOME/.config/atento/<nome-do-grupo>.toml'); print('ok')"
```

## 5. O wrapper do Tick

O agendador chama um wrapper, não o Atento direto. Ele entrega ao Atento a chave e o endereço do malote, lendo-os de um arquivo de ambiente, e não imprime nenhum valor. Grave-o em `~/.local/bin/atento-tick` e dê a ele a permissão de execução só do usuário: `chmod 700 ~/.local/bin/atento-tick`. É esse o caminho que os guias de agendamento chamam.

```bash
#!/usr/bin/env bash
set -euo pipefail
AMBIENTE="$HOME/.config/malote/ambiente"   # o arquivo de ambiente do cliente do malote
export PATH="/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin"   # o agendador só traz /usr/bin:/bin

leia() {   # leia NOME: o valor da linha NOME=..., exatamente uma; nunca imprime o valor
    local n v
    n="$(grep -cE "^(export )?$1=" "$AMBIENTE" || true)"
    if [ "$n" != 1 ]; then echo "atento-tick: $1 ausente ou repetida ($n linhas)" >&2; exit 64; fi
    v="$(grep -E "^(export )?$1=" "$AMBIENTE" | sed -E 's/^(export )?[A-Z_]+=//')"
    case "$v" in
        ""|*[[:space:]\"\']*) echo "atento-tick: $1 vazia ou com espaço ou aspas" >&2; exit 64 ;;
    esac
    printf '%s' "$v"
}

MALOTE_CHAVE_DE_ACESSO="$(leia <NOME-DA-CHAVE>)"; export MALOTE_CHAVE_DE_ACESSO
MALOTE_SERVIDOR="$(leia <NOME-DO-SERVIDOR>)"; export MALOTE_SERVIDOR
cd ~/atento
PYTHONPATH=src python3 -m atento tick
```

O que o wrapper garante:

- O arquivo tem de ter **exatamente uma linha** `NOME=` por variável. Ausente ou repetida: sai com 64 e diz qual.
- **Valor vazio**, com espaço ou aspas: sai com 64. Nunca passa adiante um valor que o shell leria diferente do arquivo.
- **Nenhum valor impresso**, nem na saída padrão nem no erro.

Atenção: se o seu cliente do malote relê o próprio arquivo de ambiente antes de cada chamada, ele sobrescreve a chave que o wrapper entregou. Nesse caso aponte a variável que ele usa para esse arquivo para `/dev/null`, no wrapper, e confira com um Tick que a chave entregue é a que vale.

## 6. Agendar com trava

O Atento não agenda: quem agenda traz a Trava de execução e o teto de tempo. Cron, timer do systemd e castor, com o teto e o intervalo para um ou mais Grupos, estão em [Agendar o Tick](agendar-o-tick.md).

## 7. Como a falha aparece

Um Tick que falha não avisa ninguém sozinho. Esta seção diz como a falha aparece e onde olhar:

- **O código de saída do Tick** é diferente de 0 (Limite Total estourado, configuração inválida, malote ou Paseo fora do ar).
- **O registro do agendador** (a saída padrão e o erro de cada execução, ou o `journalctl` do timer).
- **A Trilha de Decisões** do Grupo, em `~/.local/state/atento/<nome-do-grupo>/`, mostra o que foi avaliado e descartado.

Decida quem lê o registro e com que frequência. Um aviso automático é do sistema de logs do servidor, não do Atento.

## Parar

A Parada de Emergência é um arquivo. Rode o comando no usuário que roda o Tick:

```bash
touch ~/.local/state/atento/PARAR
```

Presente, o Tick sai com código 0 sem ler o malote nem chamar o modelo. Para parar só um Grupo, crie `PARAR` na pasta de estado dele. Detalhes em [Parar o Atento](parar-o-atento.md).

Para tirar o agendamento, apague a linha do Tick do agendador do mesmo usuário (`crontab -e`, ou desligue o timer). Conferir: o agendador não lista mais o Tick.
