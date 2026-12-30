# atento

Vigia grupos de WhatsApp e só aciona um modelo de IA quando a mensagem é com ele.

O Atento lê as mensagens que chegam pelo [malote](https://github.com/jrunic/malote), aplica um gatilho barato e determinístico (marcação, nome, citação de uma fala dele, continuação de conversa) e só chama o modelo quando há provocação. Quem envia a resposta é o programa, nunca o modelo, e dentro de limites por grupo e no total.

Status: em desenvolvimento. As versões marcadas estão nas tags do repositório.

## Depois de instalar

- [Instalar o Atento em um servidor](docs/guias/instalar-em-servidor.md)
- [Personalizar o Atento](docs/guias/personalizar-o-atento.md): mudar regras, acrescentar um Grupo, criar um Gatilho novo e agendar o Tick.
- [Ligar imagem e PDF em um Grupo](docs/guias/ligar-anexos-em-um-grupo.md): a Persona vê o que o grupo mostra, e o que o dono aceita ao ligar.

## Para quem contribui

- `CONTEXTO.md`: padrões técnicos e restrições (comece aqui)
- `docs/`: arquitetura, decisões e documentação (Diátaxis)
