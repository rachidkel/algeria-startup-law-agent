"""Post-generation citation faithfulness verifier against retrieved legal evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .arabic_nlp import EASTERN_DIGITS, extract_legal_references, normalize_arabic_and_latin
from .article_store import LegalArticle
from .retriever import RetrievalResult

ANY_LAW_CODE_RE = re.compile(
    r"(?:law|loi|decree|decret|décret|order|ordonnance|القانون|المرسوم(?:\s+التنفيذي)?|الامر)\s*"
    r"(?:no\.?|n°|رقم)?\s*(\d{2}-\d{2,3})\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class VerificationReport:
    """Audit report checking every cited law & article in the answer against retrieved evidence."""

    verified_laws: tuple[str, ...] = field(default_factory=tuple)
    unverified_laws: tuple[str, ...] = field(default_factory=tuple)
    verified_articles: tuple[str, ...] = field(default_factory=tuple)
    unverified_articles: tuple[str, ...] = field(default_factory=tuple)
    faithfulness_score: float = 1.0


def verify_citations(
    answer: str,
    results: list[RetrievalResult],
    matched_articles: list[LegalArticle],
) -> VerificationReport:
    """Check that every law code and article number mentioned in `answer` appears in evidence."""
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
    evidence_norm = normalize_arabic_and_latin(evidence_blob)
    ev_laws, ev_articles = extract_legal_references(evidence_blob)

    verified_laws: list[str] = []
    unverified_laws: list[str] = []
    for law in sorted(cited_laws):
        if law in ev_laws or law in evidence_blob:
            verified_laws.append(law)
        else:
            unverified_laws.append(law)

    verified_articles: list[str] = []
    unverified_articles: list[str] = []
    for art_ref in sorted(cited_articles):
        art_norm = normalize_arabic_and_latin(art_ref)
        base_num = art_norm.split()[0] if art_norm else art_norm
        if (
            art_norm in ev_articles
            or base_num in ev_articles
            or f"article {base_num}" in evidence_norm
            or f"art. {base_num}" in evidence_norm
            or f"art {base_num}" in evidence_norm
            or f"الماده {base_num}" in evidence_norm
            or f"ماده {base_num}" in evidence_norm
        ):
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
