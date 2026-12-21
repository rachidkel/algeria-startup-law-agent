"""Live official-portal collector for startup.dz, anpdp.dz, mde.gov.dz, and joradp.dz."""

from __future__ import annotations

import argparse
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .ingest import ingest_text

OFFICIAL_SOURCES: dict[str, dict[str, str | list[str]]] = {
    "startup_dz": {
        "url": "https://startup.dz/",
        "title": "Official Startup.dz Portal Snapshot",
        "laws": ["Executive Decree 20-254", "Executive Decree 25-311"],
    },
    "anpdp_dz": {
        "url": "https://anpdp.dz/",
        "title": "Official ANPDP Portal Snapshot",
        "laws": ["Law 18-07", "Law 25-11", "ANPDP Deliberation 01/2025"],
    },
    "mde_gov_dz": {
        "url": "https://mde.gov.dz/",
        "title": "Ministry of Knowledge Economy & Startups Snapshot",
        "laws": ["Executive Decree 20-254", "Executive Decree 25-311"],
    },
}


@dataclass(frozen=True)
class CollectionResult:
    """Result of fetching and ingesting one official portal."""

    source_key: str
    url: str
    ok: bool
    message: str
    saved_file: str = ""


def _html_to_text(html: str) -> str:
    """Extract clean readable text from HTML using BeautifulSoup if available."""
    try:
        from bs4 import BeautifulSoup  # type: ignore

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        lines = [ln.strip() for ln in soup.get_text("\n").splitlines() if len(ln.strip()) > 25]
        return "\n".join(lines[:120])
    except ImportError:
        import re

        stripped = re.sub(r"<[^>]+>", " ", html)
        stripped = re.sub(r"\s+", " ", stripped)
        return stripped[:4000]


def fetch_official_portal(source_key: str, timeout: int = 15, custom_dir: Path | None = None) -> CollectionResult:
    """Fetch an official Algerian portal and ingest its snapshot into knowledge/custom/."""
    meta = OFFICIAL_SOURCES.get(source_key)
    if not meta:
        return CollectionResult(source_key=source_key, url="", ok=False, message="Unknown source key")

    url = str(meta["url"])
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AlgeriaStartupLawAgent/1.0 (+official-portal-verifier)"},
    )
    try:
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return CollectionResult(source_key=source_key, url=url, ok=False, message=f"Network unavailable or blocked: {exc}")

    extracted = _html_to_text(html)
    if len(extracted) < 80:
        return CollectionResult(source_key=source_key, url=url, ok=False, message="Portal returned insufficient text")

    saved = ingest_text(
        text=f"Snapshot captured on {date.today().isoformat()} from {url}\n\n{extracted}",
        title=str(meta["title"]),
        legal_texts=list(meta["laws"]),
        portals=[url],
        filename=f"portal_{source_key}",
        **({"custom_dir": custom_dir} if custom_dir is not None else {}),
    )
    return CollectionResult(
        source_key=source_key,
        url=url,
        ok=True,
        message="Fetched and ingested",
        saved_file=str(saved),
    )


def refresh_all_portals() -> list[CollectionResult]:
    """Fetch and ingest all configured official portals."""
    return [fetch_official_portal(key) for key in OFFICIAL_SOURCES]


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh official Algerian startup & data protection portals")
    parser.add_argument("--source", type=str, default="all", help="startup_dz | anpdp_dz | mde_gov_dz | all")
    args = parser.parse_args()

    results = refresh_all_portals() if args.source == "all" else [fetch_official_portal(args.source)]
    for res in results:
        status = "OK" if res.ok else "SKIP/ERR"
        print(f"[{status}] {res.source_key} ({res.url}) -> {res.message} {res.saved_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
