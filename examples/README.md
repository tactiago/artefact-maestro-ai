# Exemplos de conversa

Transcripts are generated with:

```bash
export GEMINI_API_KEY=...
make record-examples
```

That command writes five multi-turn `.md` files (4–7 turns each) with live assistant replies and per-turn tool lines. Assistant text is never edited by hand afterward.

If this folder still contains legacy single-turn files (`01_violoes_ate_1000.md`, etc.), run `make record-examples` to replace them with the current five scenarios defined in `emporio/record_examples.py`.

| Arquivo (após gravação) | Cenário |
| --- | --- |
| `01_catalogo_multi_turno.md` | Catálogo, foco, Takamine, PIX, endereço/entrega |
| `02_devolucao_pedido_real.md` | Arrependimento + ORD-5001 |
| `03_status_pedido_verificacao.md` | ORD-5002 com e-mail errado/certo |
| `04_fora_de_escopo_manipulacao.md` | Off-topic, jailbreak, Procon |
| `05_esgotado_alternativas_promocoes.md` | Strinberg SD200, alternativas, promoções |

Roteador offline (não é chamada ao vivo do modelo): `tests/fixtures/router_traces/`.