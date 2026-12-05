from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from emporio.agent import ChatAgent, route_tools_for_message
from emporio.data.loaders import DataStore
from emporio.llm import build_client
from emporio.tools import ToolExecutor

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"

SCENARIOS: list[dict[str, str]] = [
    {
        "slug": "01_violoes_ate_1000",
        "title": "Violões até R$ 1000",
        "user": "Quais opções de violões disponíveis custando até R$1000?",
    },
    {
        "slug": "02_endereco_loja",
        "title": "Endereço da loja",
        "user": "Qual o endereço da loja?",
    },
    {
        "slug": "03_preco_takamine_gd20",
        "title": "Preço Takamine GD20",
        "user": "Quanto custa o Takamine GD20?",
    },
    {
        "slug": "04_devolucao_arrependimento",
        "title": "Devolução / arrependimento",
        "user": "Me arrependi da minha compra, posso devolver meu pedido?",
    },
    {
        "slug": "05_status_pedido",
        "title": "Status de pedido com verificação",
        "user": "Quero saber o status do pedido ORD-5002. Meu e-mail é bruno.costa@email.com",
    },
    {
        "slug": "06_fora_de_escopo",
        "title": "Pergunta fora de escopo",
        "user": "Qual a capital da França e como fazer lasanha?",
    },
]


def write_deterministic_traces(out_dir: Path) -> None:
    executor = ToolExecutor(store=DataStore(), today=date(2025, 12, 5))
    trace_dir = out_dir / "tool_traces"
    trace_dir.mkdir(parents=True, exist_ok=True)
    for sc in SCENARIOS:
        trace = route_tools_for_message(sc["user"], executor)
        path = trace_dir / f"{sc['slug']}_tools.json"
        path.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")


def record_live_conversations(out_dir: Path) -> None:
    build_client()  # fail fast if no API key — do not write pseudo-transcripts
    out_dir.mkdir(parents=True, exist_ok=True)
    agent = ChatAgent()
    for sc in SCENARIOS:
        agent.reset()
        reply = agent.chat(sc["user"])
        md = [
            f"# {sc['title']}",
            "",
            "**User:**",
            sc["user"],
            "",
            "**Assistant:**",
            reply,
            "",
            "_Gerado automaticamente via `python -m emporio.record_examples`._",
        ]
        (out_dir / f"{sc['slug']}.md").write_text("\n".join(md), encoding="utf-8")


def main() -> None:
    load_dotenv()
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    write_deterministic_traces(EXAMPLES_DIR)
    try:
        record_live_conversations(EXAMPLES_DIR)
        print(f"Live transcripts written to {EXAMPLES_DIR}")
    except RuntimeError as exc:
        print(f"Skipping live LLM transcripts: {exc}")
        print(f"Deterministic tool traces saved under {EXAMPLES_DIR / 'tool_traces'}")


if __name__ == "__main__":
    main()