# Item esgotado, alternativas e promoções

**Objetivo:** Giannini GF-3D Dreadnought Sunburst sem estoque, alternativas na faixa e promoções ativas (is_active no CSV oficial).

> **Gravado:** 2026-12-10 14:41 UTC | **Modelo:** gemini-2.5-flash (gemini)

### Turno 1

**Cliente:**
Vocês têm o violão Giannini GF-3D Dreadnought Sunburst disponível?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(in_stock_only=false, name_contains="Giannini GF-3D", category="violão") → 1 itens
- 🔧 tool: search_products(in_stock_only=true, category="violão", limit=3) → 3 itens

**Assistente:**
No momento, o **Giannini GF-3D Dreadnought Sunburst** está com o estoque esgotado por aqui. 

Mas temos outras ótimas opções de violões disponíveis à pronta entrega que podem te interessar:

* **Tagima Memphis AC-39 Nylon Natural** (R$ 429,90) – Excelente para quem busca conforto e um ótimo custo-benefício.
* **Rozini RC-104 Nylon Estudante** (R$ 459,90) – Um clássico nacional muito recomendado para estudo.
* **Shelby SN-100 Folk Aço Preto** (R$ 549,00) – Um violão folk com cordas de aço e visual bem marcante.

Gostaria de saber mais detalhes sobre algum desses modelos?

### Turno 2

**Cliente:**
tem alguma outra opção parecida na mesma faixa de preço?

**Ferramentas (execução ao vivo):**
- 🔧 tool: search_products(category="violão", max_price_brl=900, in_stock_only=true) → 10 itens

**Assistente:**
Como o **Giannini GF-3D Dreadnought Sunburst** (R$ 799,90) foca em cordas de aço com estilo folk/dreadnought, temos opções bem parecidas nessa mesma faixa de preço que estão disponíveis em estoque:

* **Giannini GF-1R Aço Folk Sunburst** (R$ 579,90) – Da mesma marca e com o mesmo acabamento Sunburst clássico que você gosta, também no formato folk com cordas de aço.
* **Shelby SGD-195E Elétrico Aço Sunburst** (R$ 799,00) – Um violão dreadnought elétrico com acabamento Sunburst, já vindo com captação e afinador integrado, na mesmíssima faixa de preço.
* **Tagima Dallas Tuner Aço Natural** (R$ 749,00) – Um folk de aço com afinador embutido e excelente projeção sonora.
* **Yamaha F310 Aço Natural** (R$ 699,90) – Um dos folk de aço mais tradicionais e queridos para quem busca timbre encorpado e muita durabilidade.

Alguma dessas opções combina com o que você está procurando?

### Turno 3

**Cliente:**
tem alguma promoção ativa agora?

**Ferramentas (execução ao vivo):**
- 🔧 tool: list_active_promotions() → 4 promoções

**Assistente:**
Temos sim algumas promoções ativas no momento! Veja os instrumentos que estão com desconto:

* **Kalani KAL-700T Tenor Natural** (Ukelele)
  * Preço original: R$ 359,00
  * Preço promocional: R$ 323,10
  * Desconto: 10%

* **Ohana CK-20 Concert Natural** (Ukelele)
  * Preço original: R$ 549,00
  * Preço promocional: R$ 439,20
  * Desconto: 20%

* **Crafter HT-100 Folk Aço Natural** (Violão)
  * Preço original: R$ 2.399,00
  * Preço promocional: R$ 1.967,18
  * Desconto: 18%

* **Taylor 110e Dreadnought Natural** (Violão)
  * Preço original: R$ 5.999,00
  * Preço promocional: R$ 5.519,08
  * Desconto: 8%

Sobre o **Giannini GF-3D Dreadnought Sunburst** que você estava olhando, ele infelizmente não está na lista de promoções ativas no momento. Se quiser aproveitar alguma das ofertas acima ou explorar outros modelos, é só me falar!

### O que este exemplo demonstra

Consulta de produto esgotado, busca de alternativas com search_products e list_active_promotions.

_Gerado por `make record-examples` (LLM ao vivo, sem edição manual das respostas)._