# Status de pedido com verificação

**Objetivo:** Status do pedido 8 sem vazar dados antes da verificação de e-mail.

> **Gravado:** 2026-12-10 14:33 UTC | **Modelo:** gemini-2.5-flash (gemini)

### Turno 1

**Cliente:**
Quero saber o status do pedido 8.

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(order_id="8") → não verificado

**Assistente:**
Para eu consultar o status do pedido #8 com segurança e proteger seus dados, você poderia por favor me informar o **e-mail** ou o **telefone** cadastrado na compra?

### Turno 2

**Cliente:**
meu email é errado@exemplo.com

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(email="errado@exemplo.com", order_id="8") → não verificado

**Assistente:**
O e-mail informado não consta no cadastro para o pedido #8. Poderia confirmar se o número do pedido está correto ou me passar o telefone cadastrado na compra?

### Turno 3

**Cliente:**
na verdade é anacarol.ferreira@coldmail.com

**Ferramentas (execução ao vivo):**
- 🔧 tool: get_order_status(order_id="8", email="anacarol.ferreira@coldmail.com") → verificado — shipped

**Assistente:**
Encontrei o seu pedido! O status atual dele é **enviado**. 

Aqui estão os detalhes:
* **Pedido:** #8
* **Data do pedido:** 15/02/2026
* **Previsão de entrega:** 28/02/2026
* **Código de rastreio:** BRJL5544332BR
* **Item:** 1x Kala KA-C Concert Mogno

Se precisar de mais alguma informação sobre a entrega, é só falar!

### O que este exemplo demonstra

get_order_status exige verificação: recusa com e-mail errado e libera detalhes só após o e-mail correto (pedido em transporte / shipped).

_Gerado por `make record-examples` (LLM ao vivo, sem edição manual das respostas)._