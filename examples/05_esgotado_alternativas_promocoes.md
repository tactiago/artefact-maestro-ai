# Item esgotado, alternativas e promoções

**Objetivo:** Strinberg SD200 sem estoque, alternativas na faixa e promoções ativas.

> **Gravado:** 2026-12-07 17:27 UTC | **Modelo:** gemini-2.5-flash (gemini)

### Turno 1

**Cliente:**
Vocês têm o violão Strinberg SD200 disponível?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(in_stock_only=false, name_contains="Strinberg SD200", category="violão") → 1 itens

**Assistente:**
O **Violão Strinberg SD200** custa **R$ 459,00**, mas no momento ele está esgotado, com previsão de reposição em cerca de 15 dias.

Que tal dar uma olhada em outras opções incríveis de violões que temos disponíveis a pronta entrega para você não ficar sem tocar? Posso te mostrar alguns modelos na mesma faixa de preço se quiser!

### Turno 2

**Cliente:**
tem alguma outra opção parecida na mesma faixa de preço?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(in_stock_only=true, max_price_brl=500, category="violão") → 2 itens

**Assistente:**
Temos sim ótimas alternativas à pronta entrega nessa mesma faixa de preço:

* **Violão Harmonics GVA-110** por **R$ 399,00** (temos 15 unidades em estoque)
* **Violão PHX VS-20** por **R$ 329,90** (temos 20 unidades em estoque)

O que acha de algum desses dois para garantir o seu som?

### Turno 3

**Cliente:**
tem alguma promoção ativa agora?

**Ferramentas (execução ao vivo):**
- 🔧 tool: list_active_promotions() → 2 promoções

**Assistente:**
No momento, temos duas promoções ativas: **10% de desconto em teclados** (campanha de Natal) e **20% de desconto em acessórios**. 

Para violões como o Strinberg SD200 que você estava vendo, infelizmente não temos nenhuma promoção vigente hoje, mas mantemos o preço dele em R$ 459,00 assim que nosso estoque for reposto. 

Posso te ajudar com mais alguma coisa, seja sobre os outros violões disponíveis ou nossos acessórios em promoção?

### O que este exemplo demonstra

Consulta de produto esgotado, busca de alternativas com search_products e list_active_promotions.

_Gerado por `make record-examples` (LLM ao vivo, sem edição manual das respostas)._