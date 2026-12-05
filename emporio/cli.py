from __future__ import annotations

import sys

from dotenv import load_dotenv

from emporio.agent import ChatAgent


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
        print(f"\nAssistente: {reply}\n")


if __name__ == "__main__":
    main()