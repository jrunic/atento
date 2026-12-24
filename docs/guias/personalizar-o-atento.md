---
id: 202612241601
projeto: atento
tipo: guia
escopo: repo:atento
plataforma: "*"
status: ativo
dominios: [tecnologia]
descricao: Por onde começar a ajustar o Atento depois de instalado, em três níveis, e o que quem administra a instalação faz sozinha e o que pede quem mantém o código
tags: [guia, personalizacao, customizacao]
---

# Personalizar o Atento

O Atento instalado em dry-run já vigia um Grupo. Este guia diz como mudar o que ele faz, em três níveis, do que não pede código ao que pede. Serve a quem digita os comandos e a quem os delega a uma sessão de agente: os comandos e os efeitos esperados estão escritos para os dois.

## Qual é o seu nível

| Nível | Você quer | O que muda | Guia |
|---|---|---|---|
| 1 | Mudar o tom, o material, os limites ou os Gatilhos de um Grupo que já existe | Arquivos de texto | [Mudar as regras e o contexto de um Grupo](mudar-regras-e-contexto-de-um-grupo.md) |
| 2 | Acrescentar um Grupo | Uma pasta, um workspace e um arquivo de configuração | [Acrescentar um Grupo](acrescentar-um-grupo.md) |
| 3 | Criar um Gatilho novo ou mudar o Perfil de Disparo além dos quatro Gatilhos | O código, por fork | [Criar um Gatilho ou um Perfil novo](criar-gatilho-ou-perfil-novo.md) |

Em qualquer nível, o agendamento do Tick é o do guia [Agendar o Tick](agendar-o-tick.md), e a instalação é a de [Instalar o Atento em um servidor](instalar-em-servidor.md).

## O que quem administra a instalação faz sozinha

- Editar o `CONTEXTO.md` e as regras de um Grupo, e as chaves da configuração dele, **menos** `enviar` (nível 1).
- Criar um Grupo novo em dry-run e conferir o que a Persona teria respondido (nível 2).
- Medir uma mudança de Perfil com o `repetir-dia`, sem enviar nada (níveis 1 e 3).
- Parar um Grupo, ou todos, e religar.

## O que faz com a aprovação do dono do Grupo e a sonda

O **dono do Grupo** é a pessoa que responde pelo grupo de WhatsApp e pelo que a Persona diz nele.

- **Ligar o envio de um Grupo.** Só o comando `ligar` o liga, depois de a sonda passar e com a aprovação do dono. A aprovação não se delega a um agente: o agente roda os passos até a sonda e a pessoa decide o `ligar`.
- **Mudar `modo`, `provider`, `modelo` ou `[ambiente]` de um Grupo que envia.** Muda o que a sonda mediu: desligue o envio, rode a sonda de novo e volte com o `ligar`.

## O que pede quem mantém o código

- **Mudar a Trava do modelo**, isto é, o que o modelo pode fazer na sessão do Workspace do Grupo (as permissões e o hook da pasta do Grupo, ou o cliente do agente). Afrouxá-la libera ao modelo o que a Persona não deve alcançar.
- **Mudar código**, como um Gatilho novo (nível 3).

## O que o Atento não isola

O Atento decide quando chamar o modelo e é o programa quem envia. Ele **não** isola a sessão do modelo do que o usuário do servidor alcança, nem do contexto que o provider injeta. A lista do que foi medido, e do que cada garantia não cobre, está em [O ambiente de um servidor](../referencias/ambiente-de-um-servidor.md#o-que-o-atento-não-isola). Leia antes de ligar o envio em qualquer Grupo.

## Antes de mexer: saiba parar

A Parada de Emergência é um arquivo, e deve funcionar antes de você mexer em qualquer coisa. O comando e o que ela não alcança estão em [Parar o Atento](parar-o-atento.md). Para provar na sua instalação, com o wrapper do Tick (veja [Instalar o Atento em um servidor](instalar-em-servidor.md#5-o-wrapper-do-tick)); se o agendador estiver ligado, ele também vai ver a Parada, e é o esperado:

```bash
mkdir -p ~/.local/state/atento
touch ~/.local/state/atento/PARAR
~/.local/bin/atento-tick; echo "saída $?"
rm ~/.local/state/atento/PARAR
~/.local/bin/atento-tick; echo "saída $?"
```

**Como saber que deu certo:** o primeiro Tick imprime `parado=emergencia` e sai com 0, sem ler o malote; o segundo sai com 0 sem essa linha, e o `ultimo_tick_ok_ms` do Grupo (veja [Agendar o Tick](agendar-o-tick.md#ver-se-está-viva)) volta a ser recente.
