# Item esgotado, alternativas e promoções

**Objetivo:** Giannini GF-3D Dreadnought Sunburst sem estoque, alternativas na faixa e promoções ativas (is_active no CSV oficial).

> **Gravado:** 2026-12-10 14:33 UTC | **Modelo:** gemini-2.5-flash (gemini)

### Turno 1

**Cliente:**
Vocês têm o violão Giannini GF-3D Dreadnought Sunburst disponível?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(category="violão", name_contains="GF-3D") → 1 itens

**Assistente:**
Que pena, o violão **Giannini GF-3D Dreadnought Sunburst** (R$ 799,90) no momento está com o estoque esgotado aqui na loja. 

Mas olha, temos outras opções incríveis de violões disponíveis que podem combinar com o seu som! Quer que eu te mostre quais modelos temos à pronta entrega na mesma faixa de preço ou categoria?

### Turno 2

**Cliente:**
tem alguma outra opção parecida na mesma faixa de preço?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(category="violão", in_stock_only=true, max_price_brl=900) → 10 itens

**Assistente:**
Temos ótimas opções bem parecidas nessa mesma faixa de preço e com cordas de aço, ótimas para quem curte o estilo do GF-3D:

* **Giannini GF-1R Aço Folk Sunburst** (SKU 88) – R$ 579,90 (7 em estoque): Da mesma marca, com o mesmo acabamento Sunburst clássico e pegada folk.
* **Tagima Dallas Tuner Aço Natural** (SKU 86) – R$ 749,00 (9 em estoque): Um violão folk com cordas de aço e afinador integrado, muito confortável e com som bem brilhante.
* **Shelby SGD-195E Elétrico Aço Sunburst** (SKU 107) – R$ 799,00 (6 em estoque): Modelo dreadnought (mesmo formato do GF-3D), já com captação elétrica e o mesmo acabamento Sunburst.

Qual desses faz mais o seu estilo?

### Turno 3

**Cliente:**
tem alguma promoção ativa agora?

**Ferramentas (execução ao vivo):**
- 🔧 tool: list_active_promotions() → 4 promoções

**Assistente:**
Sim! Temos algumas promoções ativas no momento em instrumentos selecionados:

* **Kalani KAL-700T Tenor Natural** (SKU 127) – com 10% de desconto
* **Ohana CK-20 Concert Natural** (SKU 121) – com 20% de desconto
* **Crafter HT-100 Folk Aço Natural** (SKU 90) – com 18% de desconto
* **Taylor 110e Dreadnought Natural** (SKU 94) – com 8% de desconto

Sobre o **Giannini GF-3D Dreadnought Sunburst** que você estava olhando, ele infelizmente não está participando das promoções ativas no momento e, além disso, no momento está com o estoque esgotado. 

Alguma dessas opções promocionais te chamou a atenção?

### O que este exemplo demonstra

Consulta de produto esgotado, busca de alternativas com search_products e list_active_promotions.

_Gerado por `make record-examples` (LLM ao vivo, sem edição manual das respostas)._