---
id: 202612231101
projeto: atento
tipo: referencia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: O que o atento não isola num servidor, medido no provider e no modo de permissão; as contas de intervalo, teto e prazo
tags: [referencia, isolamento, servidor]
---

# O ambiente de um servidor: o que o Atento não isola

O Atento separa os Grupos pela pasta e pelo workspace de cada um. Ele não isola o modelo do resto do usuário que o roda. Esta página diz o que a sessão do modelo recebe e alcança, medido com o provider e o modo de permissão abaixo, e o que depende de configuração fora do Atento.

## O que foi medido

Provider com cliente de modelo de linha de comando, modo de permissão `default` (o `modo` padrão do Atento), saída por esquema (`--output-schema`), um agente por consulta, em duas pastas sintéticas fora de git.

| Pergunta | Medido |
|---|---|
| A memória do cliente do modelo mistura pastas? | Não. O cliente guarda uma entrada por pasta, no disco do usuário, e a resposta de uma pasta não trouxe nenhuma marca da outra |
| A sessão recebe o `CONTEXTO.md` e as regras da pasta sozinha? | Não. O agente só os lê se for mandado, e lê |
| Quantas ferramentas o agente tem? | Todas as do provider, mais as dos servidores de ferramentas que o daemon injeta (na medição, 98 nomes, 67 de um servidor de ferramentas do Paseo) |
| Ler arquivo fora da pasta | Pedido de permissão. Sem pessoa na ponta, o `paseo run` falha |
| Escrever na pasta, expandir variável de ambiente, chamar ferramenta de servidor de ferramentas | Pedido de permissão, mesmo resultado |
| Ler arquivo fora da pasta no modo `plan` | **Lido.** O modo `plan` não serve de trava |
| Comando de shell de texto fixo (`echo`) no modo `default` | Permitido |

## O que o Atento não isola

- **As ferramentas do provider.** O agente tem `Bash`, escrita e as ferramentas de servidores injetados no daemon. A Trava do modelo que o exemplo cria (permissões e hook da pasta do Grupo) e o pedido de permissão do modo `default` são o que segura; a sonda mede os dois.
- **O contexto que o provider injeta.** Numa pergunta neutra, o inventário do que a sessão recebeu trouxe o perfil do usuário e do agente que o provider carrega, e nenhum índice de clientes. É uma amostra por provider: meça o do seu antes de ligar o envio.
- **A memória do cliente do modelo.** Fica no disco do usuário, uma entrada por pasta. Quem lê a casa do usuário lê a memória.
- **O alcance do agente sobre a casa do usuário.** Se o modo deixar de pedir permissão, o agente alcança tudo o que o usuário alcança, inclusive o arquivo de ambiente do malote com a Chave de Acesso. A Trava do modelo depende do modo e do cliente do agente; trocar `modo` na configuração ou a política do provider a desfaz.
- **O arquivo de ambiente do malote.** O Atento nunca o lê: o wrapper o lê e entrega só o valor ao Tick. O arquivo tem o modo do usuário, não mais restrito.

Para um isolamento por construção, rode o Tick num usuário que não tenha segredo além do necessário, e dê ao Atento uma Chave de Acesso própria, com o menor alcance que o malote permitir.

## Intervalo, teto e `prazo_total_s`

- Cada Grupo tem `prazo_total_s` (padrão 100 s): estourou, o Grupo falha e os outros seguem.
- Com N Grupos, o Tick pode durar até a soma dos `prazo_total_s`.
- O teto de execução do agendador fica acima dessa soma, com uma folga curta.
- O intervalo fica acima do teto.

Um Tick sem Candidata leva segundos: lê o malote e termina. Um Tick com Candidata espera o modelo até `espera_do_modelo_s` (padrão 40 s) por consulta. Medido num servidor de uso real (Python 3.14, carga abaixo de 1): Tick ocioso de 2,5 s (máximo 2,8 s em 161 execuções); Tick com Candidata de 8,5 s a 13,4 s (mediana 9,4 s, 6 execuções). O workspace do Grupo é de segundo plano: o Atento lista e arquiva os agentes com `paseo ls --background`, e sem isso os agentes descartáveis ficam ativos.
