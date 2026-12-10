# Exemplos de conversa (gravados ao vivo)

Cinco diálogos multi-turno devem ser gravados com `make record-examples` (mesmo agente de produção, texto do assistente sem edição manual).

**Status (10 Dec 2026):** os arquivos `01`–`05` anteriores usavam o catálogo sintético e foram removidos na migração para os CSV e políticas oficiais. Regrave com `GEMINI_API_KEY` em `.env` antes da entrega final.

| Arquivo (após gravar) | Cenário |
| --- | --- |
| `01_catalogo_multi_turno.md` | Violões até R$ 1.000, Takamine GD20, PIX, endereço e prazo em Campo Grande |
| `02_devolucao_pedido_real.md` | Arrependimento + pedido **7** (e-mail `leticia.rocha@jmail.com`) e prazo CDC de 7 dias |
| `03_status_pedido_verificacao.md` | Pedido **8** — verificação de e-mail sem vazar status |
| `04_fora_de_escopo_manipulacao.md` | Fora de escopo, injection, handoff Procon |
| `05_esgotado_alternativas_promocoes.md` | Giannini GF-3D esgotado, alternativas e promoções `is_active` |

Traces determinísticos do roteador offline ficam em `tests/fixtures/router_traces/` (não substituem as ferramentas ao vivo).