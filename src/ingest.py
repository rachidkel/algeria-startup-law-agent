"""Ingest Arabic, French, or English legal texts/notes into the agent knowledge base."""

from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path

from .arabic_nlp import extract_legal_references
from .config import CUSTOM_DIR


def _slugify(title: str) -> str:
    ascii_only = re.sub(r"[^a-zA-Z0-9]+", "_", title).strip("_").lower()
    if ascii_only:
        return ascii_only[:48]
    return f"arabic_doc_{date.today().strftime('%Y%m%d')}"


def normalize_to_markdown(
    raw_text: str,
    title: str,
    legal_texts: list[str] | None = None,
    portals: list[str] | None = None,
) -> str:
    """Structure plain Arabic or multilingual legal text into Markdown sections by Article/Heading."""
    cleaned = raw_text.strip()
    laws_found, _ = extract_legal_references(cleaned)
    all_laws = list(dict.fromkeys([*(legal_texts or []), *(sorted(laws_found))]))
    all_portals = portals or ["https://www.joradp.dz/"]

    lines = cleaned.splitlines()
    formatted_lines: list[str] = []
    has_h2 = any(re.match(r"^##\s+", ln) for ln in lines)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            formatted_lines.append("")
            continue
        if not has_h2 and re.match(r"^(?:المادة|مادة|الفصل|الباب|Article)\s+[\d٠-٩]+", stripped, re.IGNORECASE):
            formatted_lines.append(f"## {stripped}")
        else:
            formatted_lines.append(line)

    if not has_h2 and not any(ln.startswith("## ") for ln in formatted_lines):
        formatted_lines.insert(0, f"## {title}")

    header = [
        f"# {title}",
        "",
        f"Last reviewed: {date.today().isoformat()}",
        f"Primary texts: {', '.join(all_laws) if all_laws else 'User-contributed legal text'}",
        f"Official portals: {' | '.join(all_portals)}",
        "",
    ]
    return "\n".join(header + formatted_lines).strip() + "\n"


def ingest_text(
    text: str,
    title: str,
    legal_texts: list[str] | None = None,
    portals: list[str] | None = None,
    filename: str | None = None,
    custom_dir: Path = CUSTOM_DIR,
) -> Path:
    """Save structured Arabic/multilingual legal content into knowledge/custom/."""
    custom_dir.mkdir(parents=True, exist_ok=True)
    stem = _slugify(filename or title)
    target = custom_dir / f"{stem}.md"
    counter = 1
    while target.exists():
        target = custom_dir / f"{stem}_{counter}.md"
        counter += 1

    md = normalize_to_markdown(text, title=title, legal_texts=legal_texts, portals=portals)
    target.write_text(md, encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest Arabic or multilingual legal texts into the knowledge base")
    parser.add_argument("--file", type=str, required=True, help="Path to .txt or .md file containing Arabic/legal text")
    parser.add_argument("--title", type=str, required=True, help="Document title")
    parser.add_argument("--laws", type=str, default="", help="Comma-separated law/decree references")
    parser.add_argument("--portals", type=str, default="", help="Comma-separated official URLs")
    args = parser.parse_args()

    src_path = Path(args.file)
    content = src_path.read_text(encoding="utf-8")
    laws = [x.strip() for x in args.laws.split(",") if x.strip()]
    portals = [x.strip() for x in args.portals.split(",") if x.strip()]
    saved = ingest_text(content, title=args.title, legal_texts=laws, portals=portals)
    print(f"Ingested successfully -> {saved}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
