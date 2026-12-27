"""Shared answer-format and language-quality checks for offline/live answers and evaluation.

Used by both ``src.llm_client`` (Gemini validation/retry/fallback) and
``scripts/eval_answers.py`` so the assistant and its checker agree on what a
valid four-line answer is.
"""

from __future__ import annotations

import re

from .arabic_nlp import normalize_arabic_and_latin

# Four labelled lines: direct answer, duty, consequence, source.
TEMPLATE_HEADERS: dict[str, tuple[str, str]] = {
    "ar": ("من سؤالك:", "أخذته من:"),
    "ary-dz": ("من سؤالك:", "لقيتها في:"),
    "fr": ("D'après votre question :", "Je l'ai trouvé dans :"),
    "en": ("From your question:", "I got it from:"),
}

DUTY_HEADERS: dict[str, tuple[str, str]] = {
    "ar": ("ما يجب عليك فعله:", "إذا لم تفعل:"),
    "ary-dz": ("واش لازم تدير:", "إذا ما درتوش:"),
    "fr": ("Ce que vous devez faire :", "Si vous ne le faites pas :"),
    "en": ("What you must do:", "If you don't:"),
}

# Backwards-compatible aliases used by existing modules/tests.
_TEMPLATE_HEADERS = TEMPLATE_HEADERS
_DUTY_HEADERS = DUTY_HEADERS

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
LATIN_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9&'\-.]*")

# Latin acronyms, product names, portal names and legal form names allowed inside
# Arabic/Darija answers. Keep official names/domains only; DPO/41 bis stay forbidden.
ALLOWED_LATIN_TOKENS = {
    "anpdp", "cnrc", "dgi", "aws", "gcp", "azure", "sas", "spas", "spasu",
    "ifu", "ibs", "irg", "nif", "nis", "cnas", "casnos", "aapi", "eurl", "sarl", "spa",
    "startup", "startup.dz", "espace-rt.anpdp.dz", "joradp.dz", "www.joradp.dz",
    "anae.dz", "com.dz", "auto-entrepreneur", "scale-up", "scaleup", "r&d",
    "label", "e-commerce", "https", "http", "www",
    "tva", "g50", "api", "sms", "firebase", "supabase", "vercel", "netlify",
    "google", "analytics",
    "heroku", "digitalocean", "cloudflare", "openai", "anthropic",
    "anpdp.dz", "mfdgi.gov.dz", "casnos.dz", "cnas.dz", "sidjilcom.cnrc.dz", "aapi.dz",
}
_ALLOWED_LATIN_TOKENS = ALLOWED_LATIN_TOKENS

# Distinctive function words/legal words used to detect a mixed-language sentence.
FRENCH_MARKERS = {
    "vous", "votre", "devez", "les", "des", "une", "pour", "avec", "dans", "pas",
    "que", "qui", "cette", "aux", "du", "au", "est", "sont", "je", "il", "elle",
    "doit", "doivent", "sans", "chaque", "donnees", "personnelles", "declarer",
    "loi", "decret", "conformement", "selon", "mais", "ou", "sur",
}
ENGLISH_MARKERS = {
    "the", "and", "you", "your", "must", "what", "with", "from", "got", "this",
    "that", "are", "is", "to", "of", "for", "should", "only", "before", "can",
    "do", "not", "if", "have", "has", "their", "they", "which", "would", "about",
    "more", "than", "when", "where", "will", "may",
}
_FRENCH_MARKERS = FRENCH_MARKERS
_ENGLISH_MARKERS = ENGLISH_MARKERS


def strip_backticks(text: str) -> str:
    """Remove stray Markdown backticks from an answer/message."""
    return (text or "").replace("`", "")


def content_norm(text: str) -> str:
    """Lowercase/normalize accents, Arabic forms, dashes and whitespace for phrase checks."""
    text = (
        (text or "")
        .replace("–", "-")
        .replace("—", "-")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("…", "...")
    )
    text = normalize_arabic_and_latin(text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip().lower()


def answer_norm(text: str) -> str:
    """Normalize markdown and spacing for label comparison."""
    text = strip_backticks(text).replace("**", "")
    text = re.sub(r"\s*:\s*", ":", text)
    return text.strip().lower()


def answer_lines(answer: str) -> list[str]:
    """Return non-empty answer lines, ignoring blockquote notices."""
    return [
        ln.strip()
        for ln in (answer or "").splitlines()
        if ln.strip() and not ln.strip().startswith(">")
    ]


def _label_fragments(text: str) -> str:
    return content_norm(text).strip(" :")


_OUR_HEADERS = {
    lang: tuple(TEMPLATE_HEADERS[lang]) + tuple(DUTY_HEADERS[lang])
    for lang in TEMPLATE_HEADERS
}
FOREIGN_LABEL_FRAGMENTS: dict[str, tuple[str, ...]] = {}
for _lang, _headers in _OUR_HEADERS.items():
    _own = {_label_fragments(h) for h in _headers}
    _others: list[str] = []
    for _other_lang, _other_headers in _OUR_HEADERS.items():
        if _other_lang == _lang:
            continue
        for _h in _other_headers:
            _frag = _label_fragments(_h)
            if _frag not in _own and _frag not in _others:
                _others.append(_frag)
    FOREIGN_LABEL_FRAGMENTS[_lang] = tuple(_others)
_FOREIGN_LABEL_FRAGMENTS = FOREIGN_LABEL_FRAGMENTS


def check_four_line_format(
    answer: str,
    lang: str,
    *,
    min_line_length: int = 30,
    require_content: bool = False,
) -> tuple[bool, str]:
    """Return (ok, reason). Exactly four labelled lines, in the expected order/language."""
    raw_lines = answer_lines(answer)
    if len(raw_lines) != 4:
        return False, f"expected 4 lines, got {len(raw_lines)}"
    if lang not in TEMPLATE_HEADERS or lang not in DUTY_HEADERS:
        return False, f"no label table for language {lang}"
    ans_hdr, ref_hdr = TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = DUTY_HEADERS[lang]
    expected = [answer_norm(x) for x in (ans_hdr, must_hdr, if_hdr, ref_hdr)]
    for idx, (line, label) in enumerate(zip(raw_lines, expected), start=1):
        if not answer_norm(line).startswith(label):
            return False, f"line {idx} does not start with '{label}': {line[:60]!r}"
        if require_content:
            plain = strip_backticks(line).replace("**", "").replace("：", ":")
            content = plain.split(":", 1)[1] if ":" in plain else ""
            if len(content.strip()) < 2:
                return False, f"line {idx} has empty content"
    if not all(len(ln) > min_line_length for ln in raw_lines):
        return False, "one of the four lines is nearly empty"
    return True, ""


def check_language_purity(answer: str, lang: str) -> tuple[bool, str]:
    """Return (ok, reason) when the answer uses only the expected language."""
    text = answer or ""
    norm = content_norm(text)
    if lang in ("ar", "ary-dz"):
        if not ARABIC_RE.search(text):
            return False, "no Arabic script found"
        if re.search(r"\bbis\b", text, re.IGNORECASE) or re.search(r"\bDPO\b", text):
            return False, "Arabic/Darija answer contains forbidden Latin term (bis/DPO)"
        unknown: list[str] = []
        for token in LATIN_TOKEN_RE.findall(text):
            low = token.lower().strip(".")
            if low and low not in ALLOWED_LATIN_TOKENS and token not in unknown:
                unknown.append(token)
        if unknown:
            return False, f"Latin words in Arabic/Darija answer: {', '.join(unknown[:5])}"
        return True, ""

    if ARABIC_RE.search(text):
        return False, "Arabic script in non-Arabic answer"
    for fragment in FOREIGN_LABEL_FRAGMENTS.get(lang, ()):
        if fragment and fragment in norm:
            return False, f"foreign label fragment present: {fragment!r}"
    markers = FRENCH_MARKERS if lang == "en" else ENGLISH_MARKERS
    words = re.findall(r"[a-z]+", norm)
    found = sorted({word for word in words if word in markers})
    if len(found) >= 2:
        return False, f"mixed-language markers: {', '.join(found[:5])}"
    return True, ""


def check_no_ellipsis(answer: str) -> tuple[bool, str]:
    """Reject truncated answers containing an ellipsis."""
    if "..." in (answer or "") or "…" in (answer or ""):
        return False, "answer contains an ellipsis"
    return True, ""


_TERMINAL_CHARS = frozenset(".!?؟)]}»\"'”’")
_DOMAIN_END_RE = re.compile(
    r"(?:https?://\S+|(?:[a-z0-9-]+\.)+(?:dz|com|org|net|gov)(?:/\S*)?)$",
    re.IGNORECASE,
)


def check_complete_endings(answer: str) -> tuple[bool, str]:
    """Return (ok, reason) when every visible line ends like a complete sentence or source."""
    text = answer or ""
    if "..." in text or "…" in text:
        return False, "answer contains an ellipsis"
    for idx, line in enumerate(answer_lines(text), start=1):
        cleaned = re.sub(r"\*+$", "", line).rstrip()
        if not cleaned:
            continue
        if cleaned[-1] in _TERMINAL_CHARS:
            continue
        if _DOMAIN_END_RE.search(cleaned):
            continue
        return False, f"line {idx} ends mid-sentence"
    return True, ""


def validate_gemini_answer(answer: str, lang: str) -> tuple[bool, str]:
    """Validate a prepared Gemini answer.

    Returns ``(True, "")`` when valid, otherwise ``(False, reason)`` where reason is
    ``"wrong_language"`` or ``"incomplete_answer"`` so the caller can retry/fallback.
    """
    text = strip_backticks(answer or "").strip()
    if not text:
        return False, "incomplete_answer"
    purity_ok, _ = check_language_purity(text, lang)
    if not purity_ok:
        return False, "wrong_language"
    format_ok, _ = check_four_line_format(
        text, lang, min_line_length=0, require_content=True
    )
    if not format_ok:
        # Labels written in another language (but content in the target language)
        # are still a language failure, not merely a missing line.
        norm = content_norm(text)
        foreign = FOREIGN_LABEL_FRAGMENTS.get(lang, ())
        if any(fragment and fragment in norm for fragment in foreign):
            return False, "wrong_language"
        return False, "incomplete_answer"
    endings_ok, _ = check_complete_endings(text)
    if not endings_ok:
        return False, "incomplete_answer"
    return True, ""
