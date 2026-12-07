from __future__ import annotations

import sys

from dotenv import load_dotenv
from openai import APIStatusError

from emporio.agent import ChatAgent
from emporio.llm import explain_api_error


def main() -> None:
    load_dotenv()
    agent = ChatAgent()
    print("Empório da Música — assistente (pt-BR). Digite 'sair' para encerrar.\n")
    while True:
        try:
            user = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAté mais!")
            break
        if not user:
            continue
        if user.lower() in {"sair", "exit", "quit"}:
            print("Até mais! 🎶")
            break
        try:
            reply = agent.chat(user)
        except RuntimeError as exc:
            print(f"\n[erro] {exc}\n")
            sys.exit(1)
        except APIStatusError as exc:
            print(f"\n[erro] {explain_api_error(exc)}\n")
            continue
        print(f"\nAssistente: {reply}\n")


if __name__ == "__main__":
    main()