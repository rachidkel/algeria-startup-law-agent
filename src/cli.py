"""Interactive terminal CLI for the Algeria Startup & Data Law Agent."""

from __future__ import annotations

import argparse
import sys

from .agent import StartupLawAgent
from .collector import refresh_all_portals


def main() -> int:
    """Run one-shot query (--ask), portal refresh (--refresh-portals), or interactive chat."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Algeria Startup & Data Law Assistant CLI")
    parser.add_argument("--ask", type=str, help="Ask a single question and exit")
    parser.add_argument("--refresh-portals", action="store_true", help="Fetch latest snapshots from official portals")
    args = parser.parse_args()

    if args.refresh_portals:
        for res in refresh_all_portals():
            print(f"[{'OK' if res.ok else 'SKIP'}] {res.source_key}: {res.message}")
        return 0

    agent = StartupLawAgent()
    if args.ask:
        res = agent.ask(args.ask)
        print(res.answer)
        print(f"\n[Verified {int(res.faithfulness_score * 100)}% | {', '.join(res.matched_articles) or 'no exact article'}]")
        return 0

    print(
        f"Algeria Startup & Data Law Assistant (mode: {agent.settings.active_provider()} | "
        f"chunks: {len(agent.chunks)} | structured articles: {len(agent.article_store.all_articles())})"
    )
    print("Languages: Arabic | French | English | Darija. Type 'exit' to quit, 'reset' to clear.\n")
    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "q"}:
            break
        if user_input.lower() == "reset":
            agent.reset()
            print("Conversation cleared.\n")
            continue

        res = agent.ask(user_input)
        print(f"\nAssistant [{res.mode} | {res.language} | verified {int(res.faithfulness_score * 100)}%]>\n{res.answer}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
