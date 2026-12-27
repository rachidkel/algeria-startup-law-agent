"""Arabic & Algerian Darija normalization, light stemming, and legal citation extraction."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

# Eastern Arabic-Indic digits -> Western ASCII digits (e.g., ١٨-٠٧ -> 18-07)
EASTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
TATWEEL_RE = re.compile(r"\u0640+")

# Common Arabic attached prefixes to emit secondary stem tokens for high-recall retrieval
ARABIC_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ف", "ك")
ARABIC_SUFFIXES = ("ات", "ون", "ين", "ية", "ها", "هم", "هن", "كم", "نا")

# Known Algerian law/decree codes (recognised wherever they appear, even without "Law").
LAW_CODE_RE = re.compile(
    r"(?<![\d-])(?:18-07|25-11|25-10|05-01|20-254|25-311|22-09|22-18|18-05|22-23|15-20|18-04|09-04|23-197)(?![\d-])"
)

# Explicit law/decree mentions capture arbitrary codes too (e.g. "Law 99-99").
LAW_CONTEXT_RE = re.compile(
    r"(?:law|loi|decree|decret|order|ordonnance|arrete|arrêté|القانون|المرسوم(?:\s+التنفيذي)?|الامر)\s*"
    r"(?:no\.?|n°|nº|رقم)?\s*(\d{2}-\d{2,3})\b",
    re.IGNORECASE,
)

# Article markers (EN/FR/AR, singular/dual/plural). Input is already normalized
# (Arabic ة -> ه, accents stripped). Arabic markers allow attached prefixes
# (بالمادة, للمادة, والمادة, فالمادة, كالمادة, وبالمادة...).
_AR_ARTICLE_MARKER = (
    r"(?:(?:[وبفك]{0,2})?ال|[وبفك]?لل)?(?:ماده|مادتين|مادتان|مواد)"
)
ARTICLE_MARKER_RE = re.compile(
    r"(?:(?<![a-z])(?:articles?|arts?\.?)|" + _AR_ARTICLE_MARKER + r")(?=\s*\d)",
    re.IGNORECASE,
)

_ARTICLE_ID_RE = re.compile(
    r"(?P<num>\d+)"
    r"(?:"
    r"\s*(?P<mod>bis|ter|quater)\b\.?\s*(?P<sub>\d+)?"
    r"|"
    r"\s*مكرر\s*(?P<ar_sub>\d+)?"
    r")?",
    re.IGNORECASE,
)

# Range connectors after an article number: "34-36", "10 à 12" (normalized "10 a 12"),
# "10 to 12", "10 إلى 12" (normalized "10 الي 12").
_RANGE_CONNECTOR_RE = re.compile(r"\s*(?:[-–—]|to|a|au|الي|الى)\s*", re.IGNORECASE)

# List separators between article numbers: "55, 56 and 67", "12, 13, 44, and 67",
# "11 et 12", "38 و39". Oxford-style ", and" / "، و" combines two separator tokens.
_LIST_SEP_RE = re.compile(
    r"\s*(?:(?:,|،|/|&|\+|\bet\b|\band\b|\bou\b|\bor\b|\bthen\b|و|ثم)\s*)+",
    re.IGNORECASE,
)

# Unit words that mark a following number as a quantity, not another article in a list.
_UNIT_AFTER_RE = re.compile(
    r"\s*(?:hours?|days?|months?|years?|dinars?|da\b|%|percent|heures?|jours?|mois|ans?|"
    r"ساعه|ايام|يوم|سنه|سنوات|دج|بالمئه)\b",
    re.IGNORECASE,
)

# Back-compat: legacy single-article pattern (kept for callers importing it).
ARTICLE_REF_RE = _ARTICLE_ID_RE


def normalize_arabic_and_latin(text: str) -> str:
    """Normalize Arabic diacritics/orthography, Eastern digits, and Latin accents."""
    text = text.translate(EASTERN_DIGITS)
    text = ARABIC_DIACRITICS_RE.sub("", text)
    text = TATWEEL_RE.sub("", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = (
        text.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    return text


def light_arabic_stems(token: str) -> list[str]:
    """Return normalized Arabic token plus lightweight prefix/suffix stripped variants."""
    if not re.search(r"[\u0600-\u06FF]", token) or len(token) <= 3:
        return []
    variants: list[str] = []
    base = token
    for pref in ARABIC_PREFIXES:
        if base.startswith(pref) and len(base) - len(pref) >= 3:
            stripped = base[len(pref) :]
            variants.append(stripped)
            for suff in ARABIC_SUFFIXES:
                if stripped.endswith(suff) and len(stripped) - len(suff) >= 3:
                    variants.append(stripped[: -len(suff)])
            break
    for suff in ARABIC_SUFFIXES:
        if base.endswith(suff) and len(base) - len(suff) >= 3:
            variants.append(base[: -len(suff)])
            break
    return variants


def _canonical_article_id(match: re.Match[str]) -> str:
    num = str(int(match.group("num")))
    raw = match.group(0)
    if "مكرر" in raw:
        mod = "bis"
        sub = match.group("ar_sub")
    else:
        mod = (match.group("mod") or "").lower()
        sub = match.group("sub")
    if mod:
        return f"{num} {mod}" + (f" {int(sub)}" if sub else "")
    return num


def _canonical_article_string(raw: str) -> str:
    """Canonicalize a stored/queried article reference such as '45 مكرر 8' or '41 bis'."""
    text = normalize_arabic_and_latin(str(raw)).strip()
    text = re.sub(r"\s+", " ", text)
    # "45 bis. 8" / "45 bis 8" / "45 مكرر 8" -> "45 bis 8"
    m = re.match(r"^(\d+)\s*(?:bis\b\.?|مكرر)\s*(\d+)?$", text)
    if m:
        return f"{int(m.group(1))} bis" + (f" {int(m.group(2))}" if m.group(2) else "")
    m = re.match(r"^(\d+)\s*ter\b\.?\s*(\d+)?$", text)
    if m:
        return f"{int(m.group(1))} ter" + (f" {int(m.group(2))}" if m.group(2) else "")
    m = re.match(r"^(\d+)$", text)
    if m:
        return str(int(m.group(1)))
    return text


def _is_plain_number(article_id: str) -> bool:
    return article_id.isdigit()


def expand_article_ids(articles: Iterable[str]) -> set[str]:
    """Canonicalize article references and expand numeric ranges (12-13 -> {12, 13})."""
    expanded: set[str] = set()
    for raw in articles:
        text = normalize_arabic_and_latin(str(raw)).strip()
        text = re.sub(r"\s+", " ", text)
        # Ranges stored/queried as "12-13" or "10-12" (spaces around dash allowed).
        m = re.match(r"^(\d+)\s*[-–—]\s*(\d+)$", text)
        if m:
            start, end = int(m.group(1)), int(m.group(2))
            if start <= end and end - start <= 50:
                expanded.update(str(n) for n in range(start, end + 1))
            else:
                expanded.update({str(start), str(end)})
            continue
        # Ranges written with a word connector ("10 a 12", "10 to 12").
        m = re.match(r"^(\d+)\s*(?:a|au|to|الي|الى)\s*(\d+)$", text)
        if m:
            start, end = int(m.group(1)), int(m.group(2))
            if start <= end and end - start <= 50:
                expanded.update(str(n) for n in range(start, end + 1))
            else:
                expanded.update({str(start), str(end)})
            continue
        # Lists stored/queried as one string ("12, 13" / "12 و 13").
        if re.search(r"(?:,|،|/|&|\band\b|\bet\b|\bou\b|\bor\b|و)\s*\d", text):
            for part in re.split(r"\s*(?:,|،|/|&|\bet\b|\band\b|\bou\b|\bor\b|و)\s*", text):
                if part.strip():
                    expanded |= expand_article_ids([part.strip()])
            continue
        canonical = _canonical_article_string(text)
        if canonical:
            expanded.add(canonical)
    return expanded


def _parse_article_id(text: str, pos: int) -> tuple[str, int] | None:
    """Parse one article id starting at `pos`; return (canonical_id, end_pos)."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    match = _ARTICLE_ID_RE.match(text, pos)
    if not match:
        return None
    return _canonical_article_id(match), match.end()


def find_article_mentions(text: str) -> list[tuple[int, int, str]]:
    """Return (start, end, canonical_article_id) for every article mention in text.

    Supports EN/FR/AR markers, attached Arabic prefixes, dual/plural markers, lists
    (``55, 56 and 67``), ranges (``34-36``, ``10 à 12``), and bis/ter/مكرر forms.
    Ranges are expanded into individual ids sharing the range span.
    """
    norm = normalize_arabic_and_latin(text)
    mentions: list[tuple[int, int, str]] = []

    for marker in ARTICLE_MARKER_RE.finditer(norm):
        pos = marker.end()
        while pos < len(norm) and norm[pos].isspace():
            pos += 1
        first = _parse_article_id(norm, pos)
        if first is None:
            continue
        current_id, current_end = first
        # Keep the span of the current item; range/list parsing extends it.
        item_start = pos
        cursor = current_end

        while True:
            # Range? "34-36" / "10 à 12" / "10 to 12"
            range_match = _RANGE_CONNECTOR_RE.match(norm, cursor)
            if range_match and _is_plain_number(current_id):
                r_start = range_match.end()
                second = _parse_article_id(norm, r_start)
                if second is not None and _is_plain_number(second[0]):
                    end_id, end_pos = second
                    a, b = int(current_id), int(end_id)
                    if a <= b and b - a <= 50:
                        for n in range(a, b + 1):
                            mentions.append((item_start, end_pos, str(n)))
                    else:
                        mentions.append((item_start, end_pos, str(a)))
                        mentions.append((item_start, end_pos, str(b)))
                    current_id, cursor = end_id, end_pos
                    # After a range, optionally continue a list.
                    pass
                else:
                    mentions.append((item_start, current_end, current_id))
            else:
                mentions.append((item_start, current_end, current_id))

            # List continuation? ", 56" / "and 67" / "و 67"
            sep = _LIST_SEP_RE.match(norm, cursor)
            if not sep:
                break
            next_pos = sep.end()
            following = _parse_article_id(norm, next_pos)
            if following is None:
                break
            next_id, next_end = following
            # Do not treat quantities like "Article 7, 48 hours" as article lists.
            if _UNIT_AFTER_RE.match(norm, next_end):
                break
            item_start = next_pos
            current_id, cursor, current_end = next_id, next_end, next_end

    # De-duplicate overlapping identical mentions while preserving order.
    deduped: list[tuple[int, int, str]] = []
    seen: set[tuple[int, int, str]] = set()
    for item in sorted(mentions, key=lambda m: (m[0], m[1], m[2])):
        if item not in seen:
            seen.add(item)
            deduped.append(item)
    return deduped


def find_law_mentions(text: str) -> list[tuple[int, int, str]]:
    """Return (start, end, law_code) for explicit law/decree mentions and known codes."""
    norm = normalize_arabic_and_latin(text)
    found: list[tuple[int, int, str]] = []
    explicit_spans: list[tuple[int, int]] = []

    for match in LAW_CONTEXT_RE.finditer(norm):
        start, end = match.start(1), match.end(1)
        found.append((start, end, match.group(1)))
        explicit_spans.append((match.start(), match.end()))

    for match in LAW_CODE_RE.finditer(norm):
        start, end = match.start(), match.end()
        if any(s <= start and end <= e for s, e in explicit_spans):
            continue
        found.append((start, end, match.group(0)))

    found.sort(key=lambda m: (m[0], m[1], m[2]))
    deduped: list[tuple[int, int, str]] = []
    seen: set[tuple[int, int, str]] = set()
    for item in found:
        if item not in seen:
            seen.add(item)
            deduped.append(item)
    return deduped


def extract_legal_references(text: str) -> tuple[set[str], set[str]]:
    """Extract referenced Algerian law/decree codes and canonical article numbers."""
    laws = {code for _, _, code in find_law_mentions(text)}
    articles = {article for _, _, article in find_article_mentions(text)}
    return laws, articles
