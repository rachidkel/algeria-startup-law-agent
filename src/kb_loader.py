"""Load and chunk curated legal markdown files, custom Arabic/multilingual docs, and JORA PDFs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .arabic_nlp import extract_legal_references
from .config import CUSTOM_DIR, KNOWLEDGE_DIR, MANIFEST_PATH, PDF_DIR


@dataclass(frozen=True)
class LegalChunk:
    """A retrievable legal section with provenance metadata."""

    chunk_id: str
    doc_id: str
    title: str
    section: str
    content: str
    legal_texts: tuple[str, ...] = field(default_factory=tuple)
    official_portals: tuple[str, ...] = field(default_factory=tuple)
    review_status: str = "not_joradp_compared"
    last_reviewed: str = ""
    source_file: str = ""


def _split_markdown_sections(text: str, fallback_title: str) -> list[tuple[str, str]]:
    """Split markdown into (heading, body) chunks on ## and ### headings or Arabic Articles."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_h2 = fallback_title
    current_heading = fallback_title
    buffer: list[str] = []

    for line in lines:
        h2_match = re.match(r"^##\s+(.+)$", line)
        h3_match = re.match(r"^###\s+(.+)$", line)
        if h2_match:
            if buffer and current_heading != fallback_title and "\n".join(buffer).strip():
                sections.append((current_heading, buffer))
            current_h2 = h2_match.group(1).strip()
            current_heading = current_h2
            buffer = []
        elif h3_match:
            if buffer and current_heading != fallback_title and "\n".join(buffer).strip():
                sections.append((current_heading, buffer))
            current_heading = f"{current_h2} > {h3_match.group(1).strip()}"
            buffer = []
        else:
            if not line.startswith("# "):
                buffer.append(line)

    if buffer and "\n".join(buffer).strip():
        sections.append((current_heading, buffer))

    return [(heading, "\n".join(body).strip()) for heading, body in sections if "\n".join(body).strip()]


def _extract_custom_metadata(raw: str, fallback_title: str, default_reviewed: str) -> tuple[str, tuple[str, ...], tuple[str, ...], str]:
    """Extract optional title/Primary texts/Official portals/Last reviewed headers from custom files."""
    title = fallback_title
    legal_texts: list[str] = []
    portals: list[str] = []
    reviewed = default_reviewed

    for line in raw.splitlines()[:12]:
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.lower().startswith("primary texts:"):
            val = line.split(":", 1)[1].strip()
            legal_texts.extend(x.strip() for x in val.split(",") if x.strip() and x.strip() != "User-contributed legal text")
        elif line.lower().startswith("official portals:"):
            val = line.split(":", 1)[1].strip()
            portals.extend(x.strip() for x in val.split("|") if x.strip())
        elif line.lower().startswith(("last reviewed:", "last verified:")):
            reviewed = line.split(":", 1)[1].strip()

    laws_in_text, _ = extract_legal_references(raw)
    for law in sorted(laws_in_text):
        label = f"Law/Decree {law}"
        if not any(law in existing for existing in legal_texts):
            legal_texts.append(label)

    return title, tuple(legal_texts), tuple(portals), reviewed


def _load_custom_chunks(custom_dir: Path, last_reviewed: str) -> list[LegalChunk]:
    """Load user-supplied Arabic/French/English documents from knowledge/custom/."""
    if not custom_dir.exists():
        return []

    chunks: list[LegalChunk] = []
    for path in sorted(custom_dir.iterdir()):
        if not path.is_file() or path.name.lower() == "readme.md":
            continue
        suffix = path.suffix.lower()
        if suffix not in {".md", ".txt", ".json"}:
            continue

        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        if not raw:
            continue

        if suffix == ".json":
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            entries = data if isinstance(data, list) else [data]
            for idx, entry in enumerate(entries, start=1):
                if not isinstance(entry, dict) or not entry.get("content"):
                    continue
                chunks.append(
                    LegalChunk(
                        chunk_id=f"custom:{path.stem}:{idx}",
                        doc_id=f"custom_{path.stem}",
                        title=str(entry.get("title", path.stem)),
                        section=str(entry.get("section", f"Section {idx}")),
                        content=str(entry["content"]),
                        legal_texts=tuple(entry.get("legal_texts", ())),
                        official_portals=tuple(entry.get("official_portals", ())),
                        review_status="custom_user_data",
                        last_reviewed=str(entry.get("last_reviewed", entry.get("last_verified", last_reviewed))),
                        source_file=f"custom/{path.name}",
                    )
                )
            continue

        title, legal_texts, portals, reviewed = _extract_custom_metadata(raw, path.stem, last_reviewed)
        sections = _split_markdown_sections(raw, title)
        if not sections:
            sections = [(title, raw)]
        for idx, (sec_name, body) in enumerate(sections, start=1):
            chunks.append(
                LegalChunk(
                    chunk_id=f"custom:{path.stem}:{idx}",
                    doc_id=f"custom_{path.stem}",
                    title=title,
                    section=sec_name,
                    content=body,
                    legal_texts=legal_texts,
                    official_portals=portals,
                    review_status="custom_user_data",
                    last_reviewed=reviewed,
                    source_file=f"custom/{path.name}",
                )
            )
    return chunks


def _load_pdf_chunks(pdf_dir: Path, last_reviewed: str) -> list[LegalChunk]:
    """Optionally extract text chunks from official JORA PDFs dropped in knowledge/pdfs/."""
    if not pdf_dir.exists():
        return []
    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    if not pdf_files:
        return []

    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return []

    chunks: list[LegalChunk] = []
    for pdf_path in pdf_files:
        try:
            reader = PdfReader(str(pdf_path))
        except Exception:
            continue
        for page_idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if len(text) < 40:
                continue
            laws, _ = extract_legal_references(text)
            texts = tuple(sorted(laws)) or (pdf_path.stem.replace("_", " "),)
            chunks.append(
                LegalChunk(
                    chunk_id=f"pdf:{pdf_path.stem}:p{page_idx}",
                    doc_id=f"pdf_{pdf_path.stem}",
                    title=f"Official JORA PDF: {pdf_path.name}",
                    section=f"Page {page_idx}",
                    content=text,
                    legal_texts=texts,
                    official_portals=("https://www.joradp.dz/",),
                    review_status="primary_pdf_text",
                    last_reviewed=last_reviewed,
                    source_file=f"pdfs/{pdf_path.name}#page={page_idx}",
                )
            )
    return chunks


def load_knowledge_base(
    manifest_path: Path = MANIFEST_PATH,
    knowledge_dir: Path = KNOWLEDGE_DIR,
    pdf_dir: Path = PDF_DIR,
    custom_dir: Path = CUSTOM_DIR,
) -> tuple[dict, list[LegalChunk]]:
    """Load manifest metadata, curated markdown, custom Arabic/multilingual docs, and JORA PDFs."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks: list[LegalChunk] = []

    for doc in manifest.get("documents", []):
        file_path = knowledge_dir / doc["file"]
        if not file_path.exists():
            continue
        raw = file_path.read_text(encoding="utf-8")
        sections = _split_markdown_sections(raw, doc["title"])
        for idx, (section_name, body) in enumerate(sections, start=1):
            chunks.append(
                LegalChunk(
                    chunk_id=f"{doc['id']}:{idx}",
                    doc_id=doc["id"],
                    title=doc["title"],
                    section=section_name,
                    content=body,
                    legal_texts=tuple(doc.get("legal_texts", ())),
                    official_portals=tuple(doc.get("official_portals", ())),
                    review_status=doc.get(
                        "review_status",
                        doc.get("verification_status", "not_joradp_compared"),
                    ),
                    last_reviewed=doc.get(
                        "last_reviewed",
                        doc.get("last_verified", manifest.get("last_reviewed", manifest.get("last_verified", ""))),
                    ),
                    source_file=doc["file"],
                )
            )

    last_reviewed = manifest.get("last_reviewed", manifest.get("last_verified", ""))
    chunks.extend(_load_custom_chunks(custom_dir, last_reviewed))
    chunks.extend(_load_pdf_chunks(pdf_dir, last_reviewed))
    return manifest, chunks
