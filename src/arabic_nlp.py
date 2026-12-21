"""Arabic & Algerian Darija normalization, light stemming, and legal citation extraction."""

from __future__ import annotations

import re
import unicodedata

# Eastern Arabic-Indic digits -> Western ASCII digits (e.g., ١٨-٠٧ -> 18-07)
EASTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
TATWEEL_RE = re.compile(r"\u0640+")

# Common Arabic attached prefixes to emit secondary stem tokens for high-recall retrieval
ARABIC_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ف", "ك")
ARABIC_SUFFIXES = ("ات", "ون", "ين", "ية", "ها", "هم", "هن", "كم", "نا")

ARTICLE_REF_RE = re.compile(
    r"(?:article|art\.?|المادة|مادة)\s*(\d+(?:\s*(?:bis|ter|مكرر)\s*\d*)?)",
    re.IGNORECASE,
)

LAW_CODE_RE = re.compile(
    r"\b(?:18-07|25-11|20-254|25-311|22-09|22-18|18-05|22-23|15-20|18-04|09-04|23-197)\b"
)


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


def extract_legal_references(text: str) -> tuple[set[str], set[str]]:
    """Extract referenced Algerian law/decree codes and article numbers."""
    norm = text.translate(EASTERN_DIGITS)
    laws = set(LAW_CODE_RE.findall(norm))
    articles = {re.sub(r"\s+", " ", m.group(1).strip().lower()) for m in ARTICLE_REF_RE.finditer(norm)}
    return laws, articles
