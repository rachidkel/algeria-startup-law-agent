"""Post-generation citation faithfulness verifier against retrieved legal evidence.

Citations are verified as ``(law, article)`` pairs rather than as independent bags
of law codes and article numbers, so an answer cannot claim "Law 18-07, Art. 38"
when the retrieved evidence only supports Law 18-05 Art. 38.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .arabic_nlp import (
    EASTERN_DIGITS,
    LAW_CODE_RE,
    expand_article_ids,
    extract_legal_references,
    find_article_mentions,
    find_law_mentions,
    normalize_arabic_and_latin,
)
from .article_store import LegalArticle
from .retriever import RetrievalResult

ANY_LAW_CODE_RE = re.compile(
    r"(?:law|loi|decree|decret|décret|order|ordonnance|القانون|المرسوم(?:\s+التنفيذي)?|الامر)\s*"
    r"(?:no\.?|n°|رقم)?\s*(\d{2}-\d{2,3})\b",
    re.IGNORECASE,
)

# Semicolon / sentence-ending punctuation used to split evidence and answer segments.
_SEGMENT_BREAK_RE = re.compile(r"[;\n\r!?؛]+")
# Abbreviations after which a following period does not end a sentence.
_ABBREV_BEFORE_PERIOD_RE = re.compile(
    r"(?:\b(?:art|arts|no|n|al|cf|ex|p|pp|vol|fig|st|dr|mr|mrs|me|etc|av|ap|env)|\d+)$",
    re.IGNORECASE,
)

# Laws 18-07 and 25-11 are the same amended/supplemented data-protection framework:
# articles inserted by Law 25-11 are cited either under the amending law or under
# Law 18-07 as amended.
_COMPATIBLE_LAWS: dict[str, set[str]] = {
    "18-07": {"25-11"},
    "25-11": {"18-07"},
    # Law 25-10 inserts Arts. 6 bis and 31 bis into Law 05-01; both citations
    # refer to the same amended statute.
    "25-10": {"05-01"},
    "05-01": {"25-10"},
}


@dataclass(frozen=True)
class VerificationReport:
    """Audit report checking every cited law & article in the answer against retrieved evidence."""

    verified_laws: tuple[str, ...] = field(default_factory=tuple)
    unverified_laws: tuple[str, ...] = field(default_factory=tuple)
    verified_articles: tuple[str, ...] = field(default_factory=tuple)
    unverified_articles: tuple[str, ...] = field(default_factory=tuple)
    faithfulness_score: float = 1.0


def _split_sentences(text: str) -> list[str]:
    """Split text into sentence-like segments without breaking ``Art. 38`` or ``No. 18-07``."""
    segments: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        start = 0
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            split_here = False
            if ch in ";!?؛":
                split_here = True
            elif ch == ".":
                next_is_end = i + 1 >= n or line[i + 1].isspace()
                if next_is_end:
                    prefix = line[start:i]
                    if not _ABBREV_BEFORE_PERIOD_RE.search(prefix.strip()):
                        split_here = True
            if split_here:
                piece = line[start : i + 1].strip()
                if piece:
                    segments.append(piece)
                start = i + 1
            i += 1
        tail = line[start:].strip()
        if tail:
            segments.append(tail)
    return segments


def _nearest_law(
    article_span: tuple[int, int],
    law_mentions: list[tuple[int, int, str]],
) -> str | None:
    """Return the law code closest to an article mention; ties prefer a preceding law."""
    a_start, a_end = article_span
    best_key: tuple[int, int, int] | None = None
    best_law: str | None = None
    for l_start, l_end, code in law_mentions:
        if l_end <= a_start:
            distance = a_start - l_end
            order = 0  # preceding wins ties
        elif a_end <= l_start:
            distance = l_start - a_end
            order = 1
        else:
            distance = 0
            order = 0 if l_start <= a_start else 1
        key = (distance, order, -l_start)
        if best_key is None or key < best_key:
            best_key = key
            best_law = code
    return best_law


def _primary_law(parts: list[str]) -> str | None:
    """Most frequently cited known law code across a chunk's metadata and content."""
    blob = normalize_arabic_and_latin(" ".join(parts))
    counts: dict[str, int] = {}
    for match in LAW_CODE_RE.finditer(blob):
        code = match.group(0)
        counts[code] = counts.get(code, 0) + 1
    if not counts:
        return None
    return max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]


def _chunk_evidence_pairs(res: RetrievalResult) -> set[tuple[str, str]]:
    chunk = res.chunk
    pairs: set[tuple[str, str]] = set()
    metadata_parts = [
        chunk.title,
        chunk.section,
        " ".join(chunk.legal_texts),
    ]
    primary = _primary_law([*metadata_parts, chunk.content])

    segments: list[str] = []
    for meta in metadata_parts:
        segments.extend(_split_sentences(meta))
    segments.extend(_split_sentences(chunk.content))

    context_law: str | None = None
    for segment in segments:
        laws = find_law_mentions(segment)
        articles = find_article_mentions(segment)
        if laws:
            context_law = laws[-1][2]
        if not articles:
            continue
        for a_start, a_end, article_id in articles:
            law = _nearest_law((a_start, a_end), laws) if laws else None
            if law is None:
                law = context_law or primary
            if law:
                pairs.add((law, article_id))
                for alias in _COMPATIBLE_LAWS.get(law, set()):
                    pairs.add((alias, article_id))
    return pairs


def _record_evidence_pairs(art: LegalArticle) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()

    def _add(law: str, article_id: str) -> None:
        pairs.add((law, article_id))
        for alias in _COMPATIBLE_LAWS.get(law, set()):
            pairs.add((alias, article_id))

    for article_id in expand_article_ids([art.article]):
        _add(art.law_code, article_id)
    # An article's own summary may cross-reference other articles of the same law
    # (e.g. Art. 65 refers to Arts. 38 and 39); those references are part of the
    # retrieved evidence when the answer quotes the article.
    for body in (art.body_en, art.body_ar):
        if not body:
            continue
        for segment in _split_sentences(body):
            laws = find_law_mentions(segment)
            for a_start, a_end, article_id in find_article_mentions(segment):
                law = _nearest_law((a_start, a_end), laws) if laws else art.law_code
                if law:
                    _add(law, article_id)
    return pairs


def _pair_in_evidence(
    law: str,
    article_id: str,
    evidence_pairs: set[tuple[str, str]],
) -> bool:
    if (law, article_id) in evidence_pairs:
        return True
    for alias in _COMPATIBLE_LAWS.get(law, set()):
        if (alias, article_id) in evidence_pairs:
            return True
    return False


def verify_citations(
    answer: str,
    results: list[RetrievalResult],
    matched_articles: list[LegalArticle],
) -> VerificationReport:
    """Check that every law and law/article pair mentioned in `answer` is supported by evidence."""
    cited_laws, cited_articles = extract_legal_references(answer)
    cited_laws |= set(ANY_LAW_CODE_RE.findall(answer.translate(EASTERN_DIGITS)))
    if not cited_laws and not cited_articles:
        return VerificationReport(faithfulness_score=1.0)

    evidence_parts: list[str] = []
    for res in results:
        c = res.chunk
        evidence_parts.append(f"{c.title} {c.section} {' '.join(c.legal_texts)} {c.content}")
    for art in matched_articles:
        evidence_parts.append(
            f"{art.law_code} {art.law_name} {art.law_name_ar} Article {art.article} "
            f"{art.title_en} {art.title_ar} {art.body_en} {art.body_ar}"
        )
    evidence_blob = "\n".join(evidence_parts)
    ev_laws, _ = extract_legal_references(evidence_blob)

    evidence_pairs: set[tuple[str, str]] = set()
    for res in results:
        evidence_pairs |= _chunk_evidence_pairs(res)
    for art in matched_articles:
        evidence_pairs |= _record_evidence_pairs(art)
        ev_laws.add(art.law_code)
        for alias in _COMPATIBLE_LAWS.get(art.law_code, set()):
            ev_laws.add(alias)

    verified_laws: list[str] = []
    unverified_laws: list[str] = []
    for law in sorted(cited_laws):
        if law in ev_laws:
            verified_laws.append(law)
        else:
            unverified_laws.append(law)

    # Group answer segments so each article can be paired with the law cited near it.
    answer_segments = _split_sentences(answer)
    article_checks: dict[str, bool] = {}
    for article_id in cited_articles:
        article_checks.setdefault(article_id, False)

    for segment in answer_segments:
        seg_laws = find_law_mentions(segment)
        seg_articles = find_article_mentions(segment)
        if not seg_articles:
            continue
        for a_start, a_end, article_id in seg_articles:
            if article_id not in article_checks:
                continue
            law = _nearest_law((a_start, a_end), seg_laws) if seg_laws else None
            if law is not None:
                if _pair_in_evidence(law, article_id, evidence_pairs):
                    article_checks[article_id] = True
                continue
            # Unqualified article mention: attach it to any law cited elsewhere in
            # the answer, or fall back to any (law, article) pair present in evidence.
            candidate_laws = sorted(cited_laws)
            evidence_laws = sorted({code for code, _ in evidence_pairs if code not in cited_laws})
            for candidate in [*candidate_laws, *evidence_laws]:
                if _pair_in_evidence(candidate, article_id, evidence_pairs):
                    article_checks[article_id] = True
                    break

    verified_articles: list[str] = []
    unverified_articles: list[str] = []
    for art_ref in sorted(cited_articles):
        if article_checks.get(art_ref):
            verified_articles.append(art_ref)
        else:
            unverified_articles.append(art_ref)

    total = len(cited_laws) + len(cited_articles)
    verified_total = len(verified_laws) + len(verified_articles)
    score = round(verified_total / total, 2) if total else 1.0

    return VerificationReport(
        verified_laws=tuple(verified_laws),
        unverified_laws=tuple(unverified_laws),
        verified_articles=tuple(verified_articles),
        unverified_articles=tuple(unverified_articles),
        faithfulness_score=score,
    )
