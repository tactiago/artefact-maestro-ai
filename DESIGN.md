# DESIGN.md · Empório da Música

> If this file and the code disagree, the code wins until the person decides. Note the conflict under Open questions.

## Product

Painel web de atendimento da loja de instrumentos Empório da Música, em Campo Grande/MS. O cliente pergunta em português e lê a resposta no mesmo fio. A tela faz uma coisa: manter a conversa no campo de mensagem. Dispositivos: celular e laptop. O CLI continua sendo o outro canal; esta tela não o substitui.

## Audience and voice

Cliente da loja, não um operador interno. Frases curtas, pt-BR, tratamento por “você”. Dinheiro em R$, telefone (67) 3041-5500. Sem gíria forçada e sem emoji na interface (assumed).

## Mood

Words: noturno, acolhedor, direto. Never like: um workspace de IA com três colunas, um dashboard de métricas, vidro fosco, texto em degradê.

## Brand

Design system source: `web/app/globals.css`.

Marca desenhada na tela: boca de violão em traço, ao lado do nome (assumed). Fundo escuro com dois halos, âmbar e violeta, herdados do painel anterior. Acento laranja `--accent` (#e85d04). Texto do botão primário `--on-accent` (#1c0d04), porque branco sobre o laranja ficava em 3,5:1. Fonte: system sans (assumed). Não há logo arquivo.

## References

- O próprio painel anterior — take: paleta escura, acento laranja, uma coluna de leitura; avoid: o rótulo pequeno acima do título e o campo que perde o foco ao enviar.
- ThinkUI, exemplo fictício “Parley” (licença livre para adaptar, não é um produto real) — take: compositor de várias linhas, estado da ferramenta enquanto a resposta não chegou, texto do assistente fácil de ler; avoid: barra lateral, painel de fontes e seletor de modelo. A busca não achou um chat de loja equivalente.

## Constraints

Uma coluna, medida perto de 42rem. Tema escuro apenas. Alvos de toque de 44px. Contraste AA. Anel de foco só por teclado, exceto o link de pular que aparece ao receber foco. Movimento só para o texto que chega, o cursor de escrita e o estado de consulta. `prefers-reduced-motion` entrega o texto inteiro de uma vez e tira deslocamento, desfoque e pisca. Ícones: um SVG de traço, sem biblioteca. Preço só aparece depois da checagem no agente; o fluxo na tela é a resposta já verificada.

## Decisions log

- 2026-12-07 — O campo de mensagem não é desativado durante a consulta, e o cursor volta para ele depois do Enter — o cliente continuava a conversa só depois de clicar de novo, porque `disabled` tirava o foco.
- 2026-12-07 — A consulta publica o status da ferramenta na hora e o texto verificado entra em seguida, em fluxo — o cliente vê o que a loja está fazendo; preços não passam pela tela antes da checagem.
- 2026-12-07 — Texto do botão primário escuro sobre o laranja — branco no acento não passava AA.
- 2026-12-07 — Sem rótulo acima do título — o lugar da loja fica na linha de apoio, debaixo do nome.
- 2026-12-07 — Sugestões só no primeiro contato; Parar ocupa o lugar de Enviar enquanto a rede trabalha — uma ação primária por vez, e a consulta longa tem saída.
- 2026-12-07 — A mensagem vira parágrafos, listas, títulos, negrito, ênfase, código e links — o assistente já escreve markdown, e o HTML da resposta não é interpretado.

## Open questions

- Tamanho de corpo 17px e fonte do sistema (assumed). Não houve confirmação de público mais velho nem de uma família tipográfica.
- Importar os tokens para uma ferramenta de desenho não foi pedido; a folha CSS é a fonte.
