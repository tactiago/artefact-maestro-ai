# Status de pedido com verificação

**Objetivo:** Status de ORD-5002 sem vazar dados antes da verificação de e-mail.

> **Gravado:** 2026-12-07 17:26 UTC | **Modelo:** gemini-2.5-flash (gemini)

### Turno 1

**Cliente:**
Quero saber o status do pedido ORD-5002.

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(order_id="ORD-5002") → não verificado

**Assistente:**
Para que eu possa consultar o status do pedido **ORD-5002**, por favor me informe os **dois últimos dígitos do seu CPF** ou o **e-mail** cadastrado na compra. Assim consigo confirmar seus dados com segurança!

### Turno 2

**Cliente:**
meu email é errado@exemplo.com

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(order_id="ORD-5002", email="errado@exemplo.com") → não verificado

**Assistente:**
Não encontrei nenhum registro do pedido **ORD-5002** associado a esse e-mail. 

Poderia conferir se o número do pedido está correto ou me informar os **dois últimos dígitos do CPF** cadastrado na hora da compra? Se preferir, também posso te conectar com a nossa equipe de atendimento humano para verificarmos isso bem certinho para você!

### Turno 3

**Cliente:**
na verdade é bruno.costa@email.com

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(order_id="ORD-5002", email="bruno.costa@email.com") → verificado — em_transporte

**Assistente:**
Prontinho, Bruno! Localizei o seu pedido **ORD-5002** (referente à **Guitarra Tagima TG-530**, realizada no dia 28/11/2025).

Atualmente, o pedido está **em transporte** a caminho do endereço de entrega. 

Se precisar de mais alguma informação sobre a sua entrega, estou à disposição!

### O que este exemplo demonstra

get_order_status exige verificação: recusa com e-mail errado e libera detalhes só após o e-mail correto.

_Gerado por `make record-examples` (LLM ao vivo, sem edição manual das respostas)._