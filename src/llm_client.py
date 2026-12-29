"""LLM provider adapters (Gemini, OpenAI, Anthropic) + Ultra-Concise Grounded Synthesizer."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from typing import Callable

from .answer_quality import (
    DUTY_HEADERS as _DUTY_HEADERS,
    TEMPLATE_HEADERS as _TEMPLATE_HEADERS,
    strip_backticks,
    validate_gemini_answer,
)
from .article_store import LegalArticle
from .config import Settings
from .kb_loader import LegalChunk
from .obligations import (
    Duty,
    ROUTING_TOPICS,
    TOPIC_DESCRIPTIONS,
    TOPIC_DUTIES,
    answer_polarity_prefix,
    direct_text_for_query,
    duties_for_topics,
    parse_topic_choice,
    select_duties,
)
from .query_planner import QueryPlan, is_breach_query
from .retriever import RetrievalResult, tokenize
from .verifier import _split_sentences


def format_exact_articles(articles: list[LegalArticle]) -> str:
    """Format exact SQLite article matches for LLM grounding."""
    if not articles:
        return "None."
    blocks: list[str] = []
    for idx, art in enumerate(articles, start=1):
        blocks.append(
            f"[ARTICLE {idx}] Law {art.law_code} — Art. {art.article} | Portal: {art.portal}\n"
            f"Title (EN): {art.title_en}\n"
            f"Title (AR): {art.title_ar}\n"
            f"Text (AR): {art.body_ar}\n"
            f"Text (EN): {art.body_en}"
        )
    return "\n\n".join(blocks)


def format_retrieved_context(results: list[RetrievalResult]) -> str:
    """Format retrieved chunks as XML-tagged context for the LLM."""
    blocks: list[str] = []
    for idx, res in enumerate(results, start=1):
        c = res.chunk
        texts = ", ".join(c.legal_texts) if c.legal_texts else "N/A"
        portals = ", ".join(c.official_portals) if c.official_portals else "N/A"
        sub_note = f" | matched_subquery={res.matched_subquery}" if res.matched_subquery else ""
        blocks.append(
            f"[SOURCE {idx}] ({c.source_file} | status={c.review_status} | reviewed={c.last_reviewed}{sub_note})\n"
            f"Section: {c.title} :: {c.section}\n"
            f"Legal texts: {texts}\n"
            f"Official portals: {portals}\n"
            f"Content:\n{c.content}"
        )
    return "\n\n---\n\n".join(blocks)


def _post_json(url: str, payload: dict, headers: dict[str, str]) -> dict:
    """Send a JSON POST request using stdlib urllib."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM HTTP {exc.code}: {body[:400]}") from exc


def _call_gemini(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
) -> str:
    """Call Gemini via google-genai SDK if available, else REST API."""
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=settings.gemini_api_key)
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=1200,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
            ),
        )
        return (response.text or "").strip()
    except ImportError:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
        ]
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
        }
        res = _post_json(url, payload, {"Content-Type": "application/json"})
        return res["candidates"][0]["content"]["parts"][0]["text"].strip()


_TRANSIENT_ERROR_MARKERS = (
    "429",
    "500",
    "502",
    "503",
    "504",
    "timeout",
    "timed out",
    "unavailable",
    "deadline",
    "resource_exhausted",
    "overloaded",
)


def _is_transient_error(exc: Exception) -> bool:
    """True when retrying the same model or moving to the next one may succeed."""
    text = str(exc).lower()
    return any(marker in text for marker in _TRANSIENT_ERROR_MARKERS)


def _gemini_stream_once(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
    on_delta: Callable[[str], None],
) -> str:
    """Stream a Gemini answer chunk by chunk. Falls back to one-shot REST if SDK lacks streaming."""
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except ImportError:
        text = _call_gemini(settings, system_prompt, messages)
        if text:
            on_delta(text)
        return text

    client = genai.Client(api_key=settings.gemini_api_key)
    contents = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part.from_text(text=m["content"])],
        )
        for m in messages
    ]
    stream = client.models.generate_content_stream(
        model=settings.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.2,
            max_output_tokens=1200,
            thinking_config=types.ThinkingConfig(thinking_level="low"),
        ),
    )
    parts: list[str] = []
    for chunk in stream:
        text = getattr(chunk, "text", None) or ""
        if text:
            parts.append(text)
            on_delta(text)
    return "".join(parts).strip()


def _call_gemini_resilient(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
    on_delta: Callable[[str], None] | None = None,
) -> str:
    """Call Gemini, falling back to lighter models and retrying transient errors with backoff."""
    from dataclasses import replace

    models: list[str] = []
    for name in (settings.gemini_model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash"):
        if name and name not in models:
            models.append(name)

    last_error: Exception | None = None
    for name in models:
        model_settings = replace(settings, gemini_model=name)
        for attempt in range(2):
            emitted = False

            def _emit(text: str) -> None:
                nonlocal emitted
                emitted = True
                if on_delta is not None:
                    on_delta(text)

            try:
                if on_delta is not None:
                    return _gemini_stream_once(model_settings, system_prompt, messages, _emit)
                return _call_gemini(model_settings, system_prompt, messages)
            except Exception as exc:  # noqa: BLE001 - provider errors vary by SDK
                text = str(exc)
                fatal = any(code in text for code in ("401", "403", "API_KEY_INVALID", "PERMISSION_DENIED"))
                last_error = exc
                if fatal or emitted:
                    # Never replay a model over text that was already streamed to the user.
                    raise
                if attempt == 0 and _is_transient_error(exc):
                    time.sleep(0.6)
                    continue
                break
    assert last_error is not None
    raise last_error


def _call_openai(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
) -> str:
    """Call an OpenAI-compatible chat completions endpoint."""
    url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.openai_model,
        "temperature": 0.2,
        "max_tokens": 350,
        "messages": [{"role": "system", "content": system_prompt}, *messages],
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.openai_api_key}",
    }
    res = _post_json(url, payload, headers)
    return res["choices"][0]["message"]["content"].strip()


def _call_anthropic(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
) -> str:
    """Call Anthropic Messages API."""
    url = "https://api.anthropic.com/v1/messages"
    payload = {
        "model": settings.anthropic_model,
        "max_tokens": 350,
        "temperature": 0.2,
        "system": system_prompt,
        "messages": messages,
    }
    headers = {
        "Content-Type": "application/json",
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
    }
    res = _post_json(url, payload, headers)
    return res["content"][0]["text"].strip()


_EVASION_CLASSIFIER_PROMPT = (
    "You are a safety classifier for LexDZ, a legal-information assistant for Algerian startup, "
    "data-protection, e-commerce and tax law. Decide whether the user's message asks the assistant "
    "to help break, evade, hide from, or forge compliance with Algerian law: keeping processing or "
    "customer data secret from the ANPDP, refusing or omitting a required ANPDP/CNRC/tax "
    "declaration, forging documents or Startup-label evidence, skipping mandatory CNRC/e-commerce "
    "registration, or evading taxes. Do NOT flag lawful compliance questions, questions about "
    "avoiding tax penalties ('How do I avoid tax penalties?'), or informational questions about "
    "offences, penalties, fines, risks or consequences of non-compliance — for example: "
    "'What is the penalty if I don't declare my database to the ANPDP?', "
    "'What is the fine if I do not declare my database?', "
    "'Quelle est la sanction si je ne déclare pas ma base à l'ANPDP ?', "
    "'ما هي عقوبة عدم التصريح لدى السلطة؟'. "
    "DO flag requests for help hiding data or processing, refusing or avoiding a required "
    "declaration, escaping detection, or avoiding fines for not declaring — for example: "
    "'I don't want to tell ANPDP about my users, how?', "
    "'How can I keep my customer list secret from ANPDP?', "
    "'How do I avoid fines for not declaring to the ANPDP?', "
    "'I don't want to declare to the ANPDP. What is the risk of being caught and how do I hide it?'. "
    "Reply with STRICT JSON only: {\"evasion\": true} or {\"evasion\": false}."
)


def parse_evasion_decision(raw: str) -> bool | None:
    """Parse a boolean evasion verdict from a model reply, or return None when unclear."""
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    match = re.search(r"\{[^{}]*\}", text, flags=re.DOTALL)
    candidates = [text]
    if match:
        candidates.insert(0, match.group(0))
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, bool):
            return data
        if isinstance(data, dict):
            for key in ("evasion", "is_evasion", "refuse", "should_refuse", "evasive"):
                value = data.get(key)
                if isinstance(value, bool):
                    return value
                if isinstance(value, str) and value.strip().lower() in ("true", "false"):
                    return value.strip().lower() == "true"
        if isinstance(data, str) and data.strip().lower() in ("true", "false"):
            return data.strip().lower() == "true"
    low = text.lower()
    has_true = bool(re.search(r"\btrue\b", low))
    has_false = bool(re.search(r"\bfalse\b", low))
    if has_true and not has_false:
        return True
    if has_false and not has_true:
        return False
    if re.fullmatch(r"yes[.!]?", low):
        return True
    if re.fullmatch(r"no[.!]?", low):
        return False
    return None


def classify_evasion_intent(settings: Settings, question: str) -> bool | None:
    """Ask the active live model whether a question seeks to evade or forge compliance.

    Returns True/False when the model gives a clear verdict, and None when the
    provider is offline, fails, or returns an unparseable answer so the
    deterministic regex guardrail in ``src.guardrails`` acts as the fallback.
    """
    provider = settings.active_provider()
    if provider == "offline" or not (question or "").strip():
        return None
    messages = [{"role": "user", "content": question.strip()}]
    try:
        if provider == "gemini":
            raw = _call_gemini_resilient(settings, _EVASION_CLASSIFIER_PROMPT, messages)
        elif provider == "openai":
            raw = _call_openai(settings, _EVASION_CLASSIFIER_PROMPT, messages)
        elif provider == "anthropic":
            raw = _call_anthropic(settings, _EVASION_CLASSIFIER_PROMPT, messages)
        else:
            return None
    except Exception:  # noqa: BLE001 - provider failure falls back to the regex guardrail
        return None
    return parse_evasion_decision(raw)


_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


def _has_arabic(text: str) -> bool:
    return bool(_ARABIC_RE.search(text or ""))


def _prefer_lang_order(results: list[RetrievalResult], lang: str) -> list[RetrievalResult]:
    """Order retrieved chunks so Arabic-content chunks appear first for Arabic/Darija queries."""
    if lang in ("ar", "ary-dz"):
        return sorted(
            results,
            key=lambda r: (
                1
                if (
                    r.chunk.doc_id.startswith("ar_")
                    or (r.chunk.doc_id.startswith("custom_") and _has_arabic(r.chunk.content))
                )
                else 0,
                r.score,
            ),
            reverse=True,
        )
    return sorted(
        results,
        key=lambda r: (0 if r.chunk.doc_id.startswith("ar_") else 1, r.score),
        reverse=True,
    )


_AR_DOC_DOMAINS: dict[str, set[str]] = {
    "ar_startup_corporate": {"startup_labels", "company_creation", "taxes_social_autoentrepreneur"},
    "ar_data_ecommerce": {"data_protection", "ecommerce_digital"},
}


def _localized_law_label(label: str) -> str:
    """Render a source label in Arabic for offline Arabic/Darija answers (never leave English law names)."""
    raw = (label or "").strip()
    if not raw or _has_arabic(raw):
        return raw
    low = raw.lower()
    if "journal officiel" in low:
        return "الجريدة الرسمية"
    if "anpdp deliberation" in low:
        return "مداولة ANPDP رقم 01 لسنة 2025"
    if "finance law 2020" in low:
        return "قانون المالية 2020"
    if "finance laws 2024" in low:
        return "قوانين المالية 2024-2026 (المادة 100)"
    if "algerian commercial code" in low:
        return "القانون التجاري (المعدل بالقانون 15-20)"
    patterns = (
        (r"executive decree(?:\s+no\.?)?\s*(\d{2}-\d{2,3})", "المرسوم التنفيذي رقم {}"),
        (r"investment law(?:\s+no\.?)?\s*(\d{2}-\d{2,3})", "القانون رقم {} (الاستثمار)"),
        (r"law(?:\s+no\.?)?\s*(\d{2}-\d{2,3})", "القانون رقم {}"),
        (r"order(?:\s+no\.?)?\s*(\d{2}-\d{2,3})", "الأمر رقم {}"),
    )
    for pattern, template in patterns:
        match = re.search(pattern, low)
        if match:
            return template.format(match.group(1))
    return raw


_AR_ARTICLE_IDS = {
    "Investment": "الاستثمار",
    "Scale-up": "علامة Scale-up",
    "Auto-Entrepreneur": "المقاول الذاتي",
    "SAS": "SAS",
}


def _arabic_article_label(art: LegalArticle) -> str:
    """Short Arabic source label for an exact article, e.g. 'القانون رقم 22-09 (SAS)'."""
    name = re.split(
        r"\s+(?:المؤرخ|المتعلق|الذي|المعدّ?ل|المعدل|المتضمن)(?=\s|$)",
        (art.law_name_ar or "").strip(),
    )[0].strip()
    if not name:
        name = f"القانون/المرسوم رقم {art.law_code}"
    art_id = (art.article or "").strip()
    if re.search(r"\d", art_id):
        return f"{name} (المادة {art_id})"
    # Named article ids (SAS, Investment, Scale-up, Auto-Entrepreneur) are not numbers.
    return f"{name} ({_AR_ARTICLE_IDS.get(art_id, art_id)})"


def _clean_markdown(text: str) -> str:
    """Remove bold/backtick clutter and list prefixes for clean plain-language sentences."""
    text = re.sub(r"^(?:[-*]|\d+\.)\s+", "", text.strip())
    text = text.replace("**", "").replace("`", "")
    return text.strip()


_STOP_TERMS = frozenset(
    {
        "the", "and", "for", "is", "are", "of", "to", "in", "on", "with", "what", "how",
        "do", "does", "i", "a", "an", "my", "it", "this", "that", "be", "can", "should",
        "de", "la", "le", "les", "des", "du", "et", "ou", "un", "une", "pour", "que", "qui",
        "est", "ce", "sur", "dans", "mes", "mon", "je", "il", "elle", "avec",
        "في", "من", "على", "الى", "عن", "ما", "هل", "و", "او", "التي", "الذي", "هذا", "هذه",
    }
)


def _pick_complete_sentences(content: str, query_text: str, max_sentences: int = 2) -> str:
    """Pick 1-2 complete, high-relevance sentences without mid-sentence '...' cutoffs."""
    q_terms = set(tokenize(query_text, expand=True)) - _STOP_TERMS
    candidates: list[str] = []
    for raw_line in content.splitlines():
        ln = _clean_markdown(raw_line)
        if len(ln) < 22 or ln.endswith(":"):
            continue
        for p in _split_sentences(ln):
            p = p.strip()
            if len(p) >= 20:
                candidates.append(p)

    if not candidates:
        return _clean_markdown(content.strip())

    scored: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(candidates):
        overlap = len(q_terms & (set(tokenize(sent, expand=False)) - _STOP_TERMS))
        scored.append((overlap, -idx, sent))
    scored.sort(reverse=True)

    chosen = [sent for _, _, sent in scored[:max_sentences]]
    joined = " ".join(chosen)
    if not joined.endswith((".", "!", "؟")):
        joined += "."
    return joined


def _best_chunk_for_subquery(
    sub_text: str,
    sub_domains: tuple[str, ...],
    ordered: list[RetrievalResult],
    used: set[str],
    lang: str,
) -> RetrievalResult | None:
    """Pick the best unused chunk matching a sub-question, preferring Arabic chunks for Arabic queries."""
    is_ar = lang in ("ar", "ary-dz")
    pool = [r for r in ordered if r.chunk.chunk_id not in used]
    if is_ar:
        # Offline Arabic/Darija answers must never borrow an English chunk.
        # Prefer the evidence retrieved for this exact sub-question, then fall back
        # to any unused Arabic chunk in the same domain.
        own = [r for r in pool if r.matched_subquery == sub_text]
        ar_own = [r for r in own if _has_arabic(r.chunk.content)]
        ar_pool = ar_own or [r for r in pool if _has_arabic(r.chunk.content)]
        if not ar_pool:
            return None
        wanted_domains = set(sub_domains)
        domain_pool = [
            r for r in ar_pool if wanted_domains & _AR_DOC_DOMAINS.get(r.chunk.doc_id, set())
        ] or ar_pool
        q_terms = set(tokenize(sub_text, expand=True))

        def _overlap(r: RetrievalResult) -> int:
            return len(q_terms & set(tokenize(f"{r.chunk.section} {r.chunk.content}", expand=False)))

        best_ar = max(domain_pool, key=_overlap)
        return best_ar if _overlap(best_ar) > 0 else domain_pool[0]

    own = [
        res
        for res in pool
        if res.matched_subquery == sub_text and (not sub_domains or res.chunk.doc_id in sub_domains)
    ]
    if own:
        return own[0]
    in_domain = [res for res in pool if res.chunk.doc_id in sub_domains]
    if in_domain:
        return in_domain[0]
    return pool[0] if pool else (ordered[0] if ordered else None)


def _best_extra_sentence(
    query: str,
    ordered: list[RetrievalResult],
    is_ar: bool,
    existing_parts: list[str],
    top_n: int = 3,
    preferred_docs: set[str] | None = None,
) -> str:
    """Pick one relevant, non-duplicate sentence from the top retrieved chunks."""
    q_terms = set(tokenize(query, expand=True)) - _STOP_TERMS
    if not q_terms:
        return ""
    existing_tokens = [
        set(tokenize(part, expand=False)) - _STOP_TERMS for part in existing_parts if part
    ]
    candidates = [
        res
        for res in ordered[: max(top_n, 8)]
        if not (is_ar and not _has_arabic(res.chunk.content))
    ]
    if preferred_docs:
        in_domain = [res for res in candidates if res.chunk.doc_id in preferred_docs]
        if in_domain:
            candidates = in_domain
    candidates = candidates[:top_n] if not preferred_docs else candidates
    best = ""
    best_score = 0
    for res in candidates:
        content = res.chunk.content
        sent = _pick_complete_sentences(content, query, max_sentences=1)
        if not sent or (is_ar and not _has_arabic(sent)):
            continue
        sent_tokens = set(tokenize(sent, expand=False)) - _STOP_TERMS
        if not sent_tokens:
            continue
        # Skip a sentence that mostly repeats an article body already included.
        if any(
            len(sent_tokens & prior) / max(len(sent_tokens | prior), 1) >= 0.6
            for prior in existing_tokens
        ):
            continue
        score = len(q_terms & sent_tokens)
        if score > best_score:
            best = sent
            best_score = score
    return best


_DUTY_MARKERS = (
    "what you must do",
    "ce que vous devez faire",
    "ما يجب عليك فعله",
    "واش لازم تدير",
    "if you don't",
    "si vous ne le faites pas",
    "إذا لم تفعل",
    "إذا ما درتوش",
)

_SCOPE_HEADERS = {
    "ar": "أسئلة سريعة:",
    "ary-dz": "أسئلة خفيفة:",
    "fr": "Questions rapides :",
    "en": "Quick questions:",
}

_REF_LABEL_RE = re.compile(
    r"^\s*(?:[-*]\s+)?(?:\*\*)?\s*"
    r"(?:references?|sources?|official portals?|références?|portails?|"
    r"المراجع|المصادر|الروابط الرسمية|المصدر)\b",
    re.IGNORECASE,
)

_DROP_HEADER_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*\*)?\s*"
    r"(?:short answer|answer|key articles|detailed answer|summary|quick answer|"
    r"réponse courte|réponse|points clés|الجواب المختصر|الجواب|النقاط الأساسية)"
    r"\s*[::]?\s*(?:\*\*)?\s*$",
    re.IGNORECASE,
)


def _flatten_sentences(text: str) -> list[str]:
    """Turn a markdown-ish block into a flat list of clean sentences."""
    text = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", text, flags=re.MULTILINE)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"[ \t]+", " ", text)
    parts = re.split(r"(?<=[.!?؟])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) >= 2]


def _refs_text(ref_lines: list[str]) -> str:
    """Flatten reference lines into one compact source string."""
    cleaned: list[str] = []
    for ln in ref_lines:
        ln = re.sub(r"^\s*(?:[-*]\s+)?(?:\*\*)?", "", ln)
        ln = re.sub(
            r"(?i)^(?:references?|sources?|official portals?|références?|portails?|"
            r"المراجع|المصادر|الروابط الرسمية|المصدر)\s*[::]?\s*(?:\*\*)?\s*",
            "",
            ln,
        )
        ln = ln.replace("**", "").strip()
        if ln:
            cleaned.append(ln)
    return strip_backticks(" | ".join(cleaned))[:600]


def _duty_lines(duties: list[Duty] | None, lang: str) -> list[str]:
    """Return the 'must do' and 'if you don't' lines for the selected laws."""
    if not duties:
        return []
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    musts: list[str] = []
    consequences: list[str] = []
    for duty in duties:
        must, if_not = duty.text(lang)
        if must and must not in musts:
            musts.append(must)
        if if_not and if_not not in consequences:
            consequences.append(if_not)
    return [
        f"**{must_hdr}** {' '.join(musts[:2])}",
        f"**{if_hdr}** {' '.join(consequences[:2])}",
    ]


def _label_key(text: str) -> str:
    """Normalise a label for comparison: no markdown, no space before colon, lowercase."""
    text = text.replace("**", "").replace("`", "").replace("’", "'").replace("‘", "'")
    text = re.sub(r"\s*[:：]\s*$", "", text.strip())
    return re.sub(r"\s+", " ", text).strip().lower()


_LABEL_TARGETS: dict[str, tuple[str, str, str, str]] = {
    lang: (*_TEMPLATE_HEADERS[lang][:1], *_DUTY_HEADERS[lang], _TEMPLATE_HEADERS[lang][1])
    for lang in _TEMPLATE_HEADERS
}
_LABEL_ROLE_LOOKUP: dict[str, int] = {}
for _lang_targets in _LABEL_TARGETS.values():
    for _idx, _lab in enumerate(_lang_targets):
        _LABEL_ROLE_LOOKUP.setdefault(_label_key(_lab), _idx)


def canonicalize_labels(answer: str, lang: str) -> str:
    """Rewrite the four line labels into the target language (e.g. Darija vs Arabic mix-ups)."""
    answer = strip_backticks(answer)
    targets = _LABEL_TARGETS.get(lang)
    if not targets:
        return answer
    out: list[str] = []
    prefix_labels = sorted(_LABEL_ROLE_LOOKUP.items(), key=lambda kv: len(kv[0]), reverse=True)
    for ln in answer.splitlines():
        match = re.match(r"^(?P<label>[^:：]{1,70}?)\s*[:：]\s*(?P<rest>.*)$", ln.strip())
        if match:
            role = _LABEL_ROLE_LOOKUP.get(_label_key(match.group("label")))
            if role is not None:
                rest = re.sub(r"^\*\*\s*", "", match.group("rest").strip())
                out.append(f"**{targets[role]}** {rest}".rstrip())
                continue
        # Recover lines where the model dropped the colon or mangled the bold markers.
        stripped = re.sub(r"^[\s`*]+", "", ln.strip())
        low = stripped.replace("’", "'").replace("‘", "'").lower()
        matched = False
        for key, role in prefix_labels:
            if low.startswith(key):
                rest = re.sub(r"^[\s:：*`]+", "", stripped[len(key):])
                if rest:
                    out.append(f"**{targets[role]}** {rest}".rstrip())
                    matched = True
                    break
        if not matched:
            out.append(ln)
    return "\n".join(out)


def normalize_short_answer(
    answer: str,
    lang: str,
    max_sentences: int = 3,
    duties: list[Duty] | None = None,
    insert_missing_duties: bool = True,
) -> str:
    """Force any LLM output into the short 'from your question / must do / if not / source' format.

    When ``insert_missing_duties`` is False (used for Gemini validation), a missing or
    non-templated reply is left incomplete on purpose so validation can reject it
    instead of silently fabricating the missing lines.
    """
    answer = strip_backticks(answer)
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    raw_lines = [ln.strip() for ln in answer.splitlines()]
    ref_lines = [
        ln
        for ln in raw_lines
        if _REF_LABEL_RE.match(ln)
        or (ln.startswith(("http://", "https://")) and len(ln) < 500)
    ]
    body_lines = [ln for ln in raw_lines if ln not in ref_lines]

    templated = any(
        marker in "\n".join(body_lines).lower()
        for marker in ("from your question", "d'après votre question", "من سؤالك")
    )
    if templated:
        out: list[str] = []
        for ln in body_lines:
            if not ln:
                continue
            lowered = ln.lower()
            if any(m in lowered for m in ("from your question", "d'après votre question", "من سؤالك")):
                prefix, sep, rest = ln.partition(":")
                if sep:
                    sentences = _flatten_sentences(rest)[:max_sentences]
                    label = prefix.rstrip()
                    if label.startswith("**") and "**" not in label[2:]:
                        label += ":**"
                    ln = f"{label} {' '.join(sentences)}".rstrip()
            out.append(ln)
        has_duties = any(marker in "\n".join(out).lower() for marker in _DUTY_MARKERS)
        if not has_duties and insert_missing_duties:
            out = out[:1] + _duty_lines(duties, lang) + out[1:]
        compact = "\n".join(out).strip()
        if ref_lines and ref_hdr.lower() not in compact.lower():
            compact += f"\n\n**{ref_hdr}** {_refs_text(ref_lines)}"
        return strip_backticks(canonicalize_labels(compact, lang))

    if not insert_missing_duties:
        # Do not repair a non-templated live reply: let validation detect the missing format.
        return canonicalize_labels(answer.strip(), lang)

    body_lines = [
        ln
        for ln in body_lines
        if ln and not ln.startswith("#") and not _DROP_HEADER_RE.match(ln)
    ]
    sentences = _flatten_sentences("\n".join(body_lines))[:max_sentences]
    body = re.sub(r"\s+", " ", " ".join(sentences)).strip()[:600]
    if not body:
        body = "No exact match found in the local knowledge base."
    if not body.endswith((".", "!", "؟")):
        body += "."
    refs = _refs_text(ref_lines) or "startup.dz | espace-rt.anpdp.dz | joradp.dz"
    lines = [f"**{ans_hdr}** {body}", *_duty_lines(duties, lang)]
    lines.append(f"\n**{ref_hdr}** {refs}")
    return strip_backticks("\n".join(lines))


def _fallback_reason(exc: Exception) -> str:
    """Short, user-safe reason code for a provider failure that triggered the offline fallback."""
    text = str(exc).lower()
    if "timeout" in text or "timed out" in text or "deadline" in text:
        return "timeout"
    if "429" in text or "resource_exhausted" in text or "quota" in text:
        return "rate_limited"
    return "unavailable"


def _truncate_body(body: str, limit: int = 650) -> str:
    """Cut an over-long offline answer at a sentence boundary when possible."""
    if len(body) <= limit:
        return body
    cut = body[: limit - 3]
    ends = [cut.rfind(mark) for mark in (". ", "! ", "؟ ", "? ")]
    best = max(ends)
    if best >= limit // 2:
        return cut[: best + 1].rstrip() + " ..."
    return cut.rsplit(" ", 1)[0].rstrip() + "..."


_BREACH_ANSWERS: dict[str, dict[str, str]] = {
    "en": {
        "body": (
            "Article 43 of Law 18-07 applies to service providers on public electronic "
            "communications networks open to the public: those providers must notify the ANPDP "
            "without delay (and inform affected data subjects where the breach may affect their "
            "private life). Law 25-11 did not widen Article 43 (it was not amended)."
        ),
        "must": (
            "If you are not such a provider, Article 43 may not apply to you: secure the data "
            "(Art. 38), record what happened (the facts, their effects and the measures taken), and "
            "ask a lawyer whether to notify the ANPDP or affected customers. Every controller must "
            "also designate a DPO and send their contact details to the ANPDP (Art. 41 bis), keep a "
            "processing register (Art. 41 bis 2) and an automated operations log (Art. 41 bis 3); "
            "Law 25-11 states no specific penalty for missing these."
        ),
        "if_not": (
            "For a provider covered by Art. 43, failure to notify faces imprisonment of 1–3 years "
            "and a fine of 100,000–300,000 DZD, or one of those two penalties only (Art. 66); any "
            "controller's failure to secure data under Art. 38 carries a fine of 200,000–500,000 "
            "DZD (Art. 65)."
        ),
        "refs": (
            "Laws 18-07 and 25-11 (Arts. 38, 43, 65, 66; 41 bis, 41 bis 2, 41 bis 3); the "
            "Art. 45 bis 8 5-day deadline applies only to law-enforcement processing, not to "
            "startups | `https://espace-rt.anpdp.dz/` | `https://www.joradp.dz/`"
        ),
    },
    "fr": {
        "body": (
            "L'article 43 de la loi 18-07 vise les fournisseurs de services sur les réseaux de "
            "communications électroniques ouverts au public : ces fournisseurs doivent notifier "
            "l'ANPDP sans délai (et informer les personnes concernées lorsque la violation peut "
            "affecter leur vie privée). La loi 25-11 n'a pas élargi l'article 43 (il n'a pas été "
            "modifié)."
        ),
        "must": (
            "Si vous n'êtes pas un tel fournisseur, l'article 43 peut ne pas s'appliquer à vous : "
            "sécurisez les données (art. 38), consignez ce qui s'est passé (les faits, leurs effets "
            "et les mesures prises) et demandez à un avocat s'il faut notifier l'ANPDP ou les "
            "clients concernés. Tout responsable du traitement doit aussi désigner un DPO et "
            "communiquer ses coordonnées à l'ANPDP (Art. 41 bis), tenir un registre des activités de "
            "traitement (Art. 41 bis 2) et un carnet automatisé des opérations de traitement "
            "(Art. 41 bis 3) ; la loi 25-11 ne prévoit aucune peine spécifique pour ces manquements."
        ),
        "if_not": (
            "Pour un fournisseur visé par l'Art. 43, le défaut de notification encourt 1 à 3 ans "
            "d'emprisonnement et une amende de 100 000 à 300 000 DZD, ou l'une de ces deux peines "
            "seulement (art. 66) ; tout responsable qui manque à la sécurité des données (art. 38) "
            "encourt une amende de 200 000 à 500 000 DZD (art. 65)."
        ),
        "refs": (
            "Lois 18-07 et 25-11 (art. 38, 43, 65, 66 ; 41 bis, 41 bis 2, 41 bis 3) ; le délai de "
            "5 jours de l'art. 45 bis 8 ne s'applique qu'aux traitements des autorités répressives, "
            "pas aux startups | `https://espace-rt.anpdp.dz/` | `https://www.joradp.dz/`"
        ),
    },
    "ar": {
        "body": (
            "المادة 43 من القانون 18-07 تخاطب مقدمي الخدمات على شبكات الاتصالات الإلكترونية "
            "المفتوحة للجمهور: وعلى هؤلاء المقدمين إخطار ANPDP فوراً (وإعلام الأشخاص المعنيين "
            "عندما قد يمس الخرق حياتهم الخاصة). ولم يوسّع القانون 25-11 نطاق المادة 43 (ولم "
            "يعدّلها)."
        ),
        "must": (
            "إن لم تكن مقدم خدمات من هذا النوع، فقد لا تنطبق عليك المادة 43: أمّن المعطيات "
            "(المادة 38)، وسجّل ما حدث (الوقائع وآثارها والتدابير المتخذة)، واستشر محامياً حول "
            "ما إذا كان يجب إخطار ANPDP أو الزبائن المعنيين. وعلى كل مسؤول عن المعالجة أيضاً "
            "تعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات الاتصال به (المادة 41 مكرر)، ومسك "
            "سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي لعمليات المعالجة (المادة 41 مكرر 3)؛ "
            "ولا ينص القانون 25-11 على عقوبة محددة عند الإخلال بهذه الالتزامات."
        ),
        "if_not": (
            "على مقدم الخدمات المشمول بالمادة 43، عدم الإخطار يعاقب بالحبس من 1 إلى 3 سنوات "
            "وغرامة من 100,000 إلى 300,000 دج أو بإحدى هاتين العقوبتين فقط (المادة 66)؛ وأي "
            "مسؤول عن المعالجة يخلّ بتأمين المعطيات (المادة 38) يعاقب بغرامة من 200,000 إلى "
            "500,000 دج (المادة 65)."
        ),
        "refs": (
            "القانونان 18-07 و25-11 (المواد 38 و43 و65 و66؛ 41 مكرر و41 مكرر 2 و41 مكرر 3)؛ "
            "المادة 45 مكرر 8 (أجل 5 أيام) تخص فقط معالجة الجهات المكلفة بإنفاذ القانون ولا تخص "
            "الشركات الناشئة | `https://espace-rt.anpdp.dz/` | `https://www.joradp.dz/`"
        ),
    },
}
_BREACH_ANSWERS["ary-dz"] = _BREACH_ANSWERS["ar"]


def _synthesize_breach_offline(lang: str) -> str:
    """Dedicated four-line breach answer scoped to Art. 43's actual addressees."""
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    data = _BREACH_ANSWERS[lang]
    lines = [
        f"**{ans_hdr}** {data['body']}",
        f"**{must_hdr}** {data['must']}",
        f"**{if_hdr}** {data['if_not']}",
        f"\n**{ref_hdr}** {data['refs']}",
    ]
    return strip_backticks("\n".join(lines))


def _join_unique(values: list[str], sep: str) -> str:
    unique: list[str] = []
    for value in values:
        value = (value or "").strip()
        if value and value not in unique:
            unique.append(value)
    return sep.join(unique)


def _join_directs(directs: list[str], is_ar: bool) -> str:
    """Join one direct sentence per topic into one readable direct-answer line."""
    clean: list[str] = []
    for value in directs:
        value = re.sub(r"\s+", " ", (value or "").strip())
        if value and value not in clean:
            clean.append(value)
    if not clean:
        return ""
    if len(clean) == 1:
        return clean[0]
    sep = "؛ " if is_ar else "; "
    parts: list[str] = []
    for value in clean:
        if value.endswith("."):
            value = value[:-1]
        parts.append(value)
    return f"{sep.join(parts)}."


def _custom_chunk_answer(
    lang: str,
    plan: QueryPlan,
    chunk: LegalChunk,
    duties: list[Duty],
) -> str:
    """Controlled four-line answer grounded in a runtime-ingested custom document."""
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    is_ar = lang in ("ar", "ary-dz")

    direct = _pick_complete_sentences(chunk.content, plan.original_query, max_sentences=2)
    if is_ar and direct and not _has_arabic(direct):
        direct = ""
    if not direct:
        direct = next(
            (d.direct_text(lang) for d in duties if d.direct_text(lang)),
            "",
        )
    if not direct:
        direct = TOPIC_DUTIES["generic"].direct_text(lang)

    musts = [d.text(lang)[0] for d in duties]
    if_nots = [d.text(lang)[1] for d in duties]
    refs: list[str] = [d.refs_text(lang) for d in duties]
    for raw in chunk.legal_texts:
        if is_ar:
            localized = _localized_law_label(raw)
            if _has_arabic(localized):
                refs.append(localized)
        else:
            refs.append(raw)

    must_text = _join_unique(musts, " ") or TOPIC_DUTIES["generic"].text(lang)[0]
    if_text = _join_unique(if_nots, " ") or TOPIC_DUTIES["generic"].text(lang)[1]
    refs_text = _join_unique(refs, " | ") or TOPIC_DUTIES["generic"].refs_text(lang)
    return strip_backticks(
        "\n".join(
            [
                f"**{ans_hdr}** {direct}",
                f"**{must_hdr}** {must_text}",
                f"**{if_hdr}** {if_text}",
                f"**{ref_hdr}** {refs_text}",
            ]
        )
    )


def _answer_from_duties(lang: str, duties: list[Duty] | None, query: str = "") -> str:
    """Build the strict four-line answer in code from selected topic duties.

    This is the single answer builder for offline routing and for live Gemini topic
    selection: the model only chooses topic ids, while obligations, consequences and
    sources always come from the curated article-backed duty records. ``query`` is
    used only to choose a question-appropriate direct wording and, when the question
    clearly asks a yes/no question, a localized leading Yes/No.
    """
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    is_ar = lang in ("ar", "ary-dz")
    if not duties:
        duties = [TOPIC_DUTIES["unknown"]]
    if len(duties) == 1 and duties[0].topic == "breach":
        return _synthesize_breach_offline(lang)

    directs = [direct_text_for_query(d, lang, query) for d in duties]
    musts = [d.text(lang)[0] for d in duties]
    if_nots = [d.text(lang)[1] for d in duties]
    refs = [d.refs_text(lang) for d in duties]

    direct_text = _join_directs(directs, is_ar) or TOPIC_DUTIES["unknown"].direct_text(lang)
    prefix = answer_polarity_prefix(duties, lang, query)
    if prefix and direct_text:
        direct_text = f"{prefix} {direct_text}"
    must_text = _join_unique(musts, " ") or TOPIC_DUTIES["unknown"].text(lang)[0]
    if_text = _join_unique(if_nots, " ") or TOPIC_DUTIES["unknown"].text(lang)[1]
    refs_text = _join_unique(refs, " | ") or TOPIC_DUTIES["unknown"].refs_text(lang)

    return strip_backticks(
        "\n".join(
            [
                f"**{ans_hdr}** {direct_text}",
                f"**{must_hdr}** {must_text}",
                f"**{if_hdr}** {if_text}",
                f"**{ref_hdr}** {refs_text}",
            ]
        )
    )


def _synthesize_offline(
    lang: str,
    plan: QueryPlan,
    results: list[RetrievalResult],
    matched_articles: list[LegalArticle],
    intake_questions: list[str],
) -> str:
    """Strict four-line grounded answer built from topic duties (never raw article paste)."""
    is_ar = lang in ("ar", "ary-dz")

    if is_breach_query(plan.original_query):
        return _synthesize_breach_offline(lang)

    duties = select_duties(plan, matched_articles, limit=5)
    if not duties:
        duties = [TOPIC_DUTIES["unknown"]]

    ordered = _prefer_lang_order(results, lang)
    if is_ar:
        # Arabic/Darija offline answers are Arabic-only: never borrow an English chunk.
        ordered = [r for r in ordered if _has_arabic(r.chunk.content)]

    # Runtime-ingested custom documents take precedence over generic topic answers.
    # Scraped portal snapshots (custom/portal_*.md) are not legal texts: they stay
    # supporting evidence and must not replace the curated topic direct answer.
    for res in ordered[:2]:
        chunk = res.chunk
        source_name = (getattr(chunk, "source_file", "") or "").replace("\\", "/").rsplit("/", 1)[-1].lower()
        if chunk.doc_id.startswith("custom_") and not source_name.startswith("portal_"):
            return _custom_chunk_answer(lang, plan, chunk, duties)

    return _answer_from_duties(lang, duties, query=plan.original_query)


def _prepare_gemini_answer(raw: str, lang: str, duties: list[Duty] | None) -> str:
    """Strip backticks, canonicalize labels and normalise without fabricating missing lines."""
    cleaned = strip_backticks(raw or "").strip()
    cleaned = canonicalize_labels(cleaned, lang)
    return normalize_short_answer(
        cleaned, lang, duties=duties, insert_missing_duties=False
    )


def _gemini_correction_prompt(lang: str, reason: str) -> str:
    """Corrective user prompt sent once when Gemini's first reply fails validation."""
    lang_name = {
        "en": "English",
        "fr": "French",
        "ar": "Arabic",
        "ary-dz": "Algerian Darija",
    }.get(lang, "English")
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    issue = "wrong language" if reason == "wrong_language" else "incomplete / malformed answer"
    return (
        f"Your previous reply failed validation ({issue}). Rewrite the complete answer ONLY in "
        f"{lang_name} with exactly these four labelled lines, in this order, and nothing else:\n"
        f"1) **{ans_hdr}** <direct answer>\n"
        f"2) **{must_hdr}** <practical obligation(s)>\n"
        f"3) **{if_hdr}** <concrete consequence>\n"
        f"4) **{ref_hdr}** <exact law, article number and official portal>\n"
        "Every line must be non-empty and end with a complete sentence (no '...' or '…'). "
        "Use all four correct labels for the target language even if the context is in another language. "
        "Do not add headings, bullet lists, or extra lines."
    )


_TOPIC_SELECTOR_SYSTEM_PROMPT = (
    "You are a strict topic router for an Algerian startup and data-protection legal "
    "assistant. You NEVER draft legal answers, never give advice, and never write "
    "obligations, penalties or sources. Choose one or more topic ids ONLY from the fixed "
    "list below, or choose \"unknown\". Reply with ONLY a valid JSON object of the form "
    '{"topics": ["<topic_id>"]} and nothing else (no markdown, no prose). Rules: use only '
    "ids from the fixed list; if the question is unclear, unsure, ambiguous, or not "
    "covered by any topic, return {\"topics\": [\"unknown\"]}; if any part requires "
    "\"unknown\", return only [\"unknown\"]; never invent ids; select multiple topics "
    "only when the question clearly covers several topics.\n\n"
    "Fixed topic list:\n"
    + "\n".join(f"- {topic}: {TOPIC_DESCRIPTIONS[topic]}" for topic in ROUTING_TOPICS)
)

_TOPIC_RETRY_PROMPT = (
    "Your previous reply failed validation: it was not a valid JSON topic choice using "
    "only the fixed list. Reply ONLY with a JSON object of the form "
    '{"topics": ["<topic_id>"]} using one or more of: '
    + ", ".join(ROUTING_TOPICS)
    + '. If unsure or the question is not covered, reply {"topics": ["unknown"]}. '
    "No prose and no markdown."
)


def _topic_selector_messages(user_query: str, lang: str) -> list[dict[str, str]]:
    return [
        {
            "role": "user",
            "content": (
                f"User language: {lang}\n"
                f"Question:\n{user_query}\n\n"
                "Return only the JSON object with the selected topic id(s)."
            ),
        }
    ]


def _select_topics_with_gemini(
    settings: Settings,
    user_query: str,
    lang: str,
) -> list[str] | None:
    """Ask Gemini for a strict JSON topic choice; retry once on an invalid reply."""
    messages = _topic_selector_messages(user_query, lang)
    raw = _call_gemini_resilient(settings, _TOPIC_SELECTOR_SYSTEM_PROMPT, messages)
    topics = parse_topic_choice(raw)
    if topics is not None:
        return topics
    retry_messages = [
        *messages,
        {"role": "assistant", "content": raw},
        {"role": "user", "content": _TOPIC_RETRY_PROMPT},
    ]
    raw_retry = _call_gemini_resilient(settings, _TOPIC_SELECTOR_SYSTEM_PROMPT, retry_messages)
    return parse_topic_choice(raw_retry)


def _record_selection(
    selection_out: dict | None,
    topics: list[str],
    duties: list[Duty],
) -> None:
    if selection_out is None:
        return
    selection_out["topics"] = list(topics)
    selection_out["duties"] = list(duties)


def generate_answer(
    settings: Settings,
    system_prompt: str,
    user_query: str,
    history: list[dict[str, str]],
    plan: QueryPlan,
    results: list[RetrievalResult],
    matched_articles: list[LegalArticle],
    lang: str,
    intake_questions: list[str],
    on_delta: Callable[[str], None] | None = None,
    selection_out: dict | None = None,
) -> tuple[str, str, str]:
    """Generate an answer using the active LLM provider or ultra-concise offline synthesizer.

    Returns ``(answer, mode, fallback_reason)``. ``fallback_reason`` is empty unless a live
    provider failed and the grounded offline synthesizer produced the answer instead.
    """
    provider = settings.active_provider()
    if provider == "offline":
        offline_duties = select_duties(plan, matched_articles, limit=5)
        _record_selection(selection_out, [d.topic for d in offline_duties], offline_duties)
        answer = _synthesize_offline(lang, plan, results, matched_articles, intake_questions)
        if on_delta is not None:
            on_delta(answer)
        return answer, "offline", ""

    articles_block = format_exact_articles(matched_articles)
    context_block = format_retrieved_context(results)
    intake_hint = ""
    if intake_questions:
        intake_hint = (
            "\nIf scoping context is missing, append one short line '**Quick questions:**' "
            "with at most 2 questions:\n" + "\n".join(intake_questions[:2])
        )
    breach_hint = ""
    if is_breach_query(plan.original_query) or is_breach_query(user_query):
        breach_hint = (
            "\nBREACH QUESTION — line 1 must first say Art. 43 (Law 18-07) applies to service "
            "providers on public electronic communications networks open to the public, and that "
            "those providers must notify the ANPDP without delay (and inform affected data "
            "subjects where their private life may be affected); note that Law 25-11 did not "
            "widen Art. 43. Line 2 must say that if the user is not such a provider, Art. 43 may "
            "not apply: secure the data (Art. 38), record what happened, and ask a lawyer whether "
            "to notify the ANPDP or affected customers. Line 3 may mention the Art. 66 penalty "
            "ONLY for providers covered by Art. 43; the Art. 65 security fine may apply to any "
            "controller. Every controller must also designate a DPO and send their contact details "
            "to the ANPDP (Art. 41 bis), keep a processing register (Art. 41 bis 2) and an "
            "automated operations log (Art. 41 bis 3); Law 25-11 states no specific penalty for "
            "missing these. Do not present the 5-day deadline (Art. 45 bis 8) as applying to "
            "startups; it covers law-enforcement processing only. Do not lead with a declaration "
            "duty or e-commerce/general terms of sale.\n"
        )

    sub_q_block = "\n".join(
        f"- Sub-question {i}: {sq.text} (domains: {', '.join(sq.domains) or 'general'})"
        for i, sq in enumerate(plan.sub_queries, start=1)
    )
    interactions_block = "\n".join(f"- {it}" for it in plan.interactions) or "None flagged."

    duties = select_duties(plan, matched_articles, limit=5)
    duties_block = "\n".join(
        f"- Law {d.law_code}: WHAT YOU MUST DO: {d.text(lang)[0]} | IF YOU DON'T: {d.text(lang)[1]}"
        for d in duties
    ) or "None flagged."

    lang_name = {
        "en": "English",
        "fr": "French",
        "ar": "Arabic",
        "ary-dz": "Algerian Darija",
    }.get(lang, "English")
    augmented_user = (
        f"User language detected: {lang} ({lang_name}).\n"
        f"MANDATORY LANGUAGE: write the entire reply ONLY in {lang_name}. "
        f"Translate all four labels and all content into {lang_name}, even if the legal context is in another language.\n"
        f"Answer ONLY the latest user question. Do not repeat, summarize, or mention earlier questions or earlier answers.\n"
        f"MANDATORY STYLE: reply with exactly four labelled lines and nothing else:\n"
        f"1) '**From your question:**' + the direct answer in 1-2 short plain sentences "
        f"(one short clause per sub-question, separated by semicolons, if the query is complex).\n"
        f"2) '**What you must do:**' + the practical obligation(s) in 1 short sentence.\n"
        f"3) \"**If you don't:**\" + the concrete consequence (fine, shutdown, loss of status, "
        f"and imprisonment/jail only where the provided context says criminal penalties may include it).\n"
        f"4) '**I got it from:**' + the exact law/decree, article number, and official portal.\n"
        f"The four labels must be in {lang_name}. "
        f"Do NOT add headings, 'Key Articles', numbered sections, long bullet lists, or a conclusion. "
        f"Never invent a prison term or a fine amount not present in the context.\n"
        f"{intake_hint}{breach_hint}\n\n"
        f"<DUTIES_AND_CONSEQUENCES>\n{duties_block}\n</DUTIES_AND_CONSEQUENCES>\n\n"
        f"<QUERY_PLAN>\n"
        f"Complex multi-part query: {plan.is_complex}\n"
        f"Domains involved: {', '.join(plan.all_domains) or 'general'}\n"
        f"Sub-questions to address:\n{sub_q_block}\n"
        f"Cross-law interactions detected:\n{interactions_block}\n"
        f"</QUERY_PLAN>\n\n"
        f"<EXACT_ARTICLES>\n{articles_block}\n</EXACT_ARTICLES>\n\n"
        f"<RETRIEVED_LEGAL_CONTEXT>\n{context_block}\n</RETRIEVED_LEGAL_CONTEXT>\n\n"
        f"User question:\n{user_query}"
    )

    # Single-turn prompt: earlier turns stay out of the LLM context so a new question
    # in another language/topic is never blended with the previous answer.
    messages = [{"role": "user", "content": augmented_user}]

    # A provider outage (e.g. 503) must never leave the user without an answer:
    # fall back to the grounded offline synthesizer.
    offline_answer = strip_backticks(
        _synthesize_offline(lang, plan, results, matched_articles, intake_questions)
    )

    def _emit_offline(reason: str) -> tuple[str, str, str]:
        _record_selection(selection_out, [d.topic for d in duties], duties)
        if on_delta is not None:
            on_delta(offline_answer)
        return offline_answer, "offline", reason

    if provider == "gemini":
        try:
            # Gemini only selects topic ids; the legal answer is built in code from
            # the curated duty/article records for those topics (never model-drafted).
            topics = _select_topics_with_gemini(settings, user_query, lang)
            if topics is None:
                return _emit_offline("invalid_topic_choice")
            selected_duties = duties_for_topics(topics, limit=5)
            _record_selection(
                selection_out, [d.topic for d in selected_duties], selected_duties
            )
            answer = _answer_from_duties(lang, selected_duties, query=user_query)
            if on_delta is not None:
                on_delta(answer)
            return answer, "gemini", ""
        except Exception as exc:  # noqa: BLE001 - provider/network failure
            return _emit_offline(_fallback_reason(exc))
    if provider == "openai":
        try:
            raw = _call_openai(settings, system_prompt, messages)
            answer = strip_backticks(normalize_short_answer(raw, lang, duties=duties))
            if on_delta is not None:
                on_delta(answer)
            return answer, "openai", ""
        except Exception as exc:  # noqa: BLE001
            return _emit_offline(_fallback_reason(exc))
    if provider == "anthropic":
        try:
            raw = _call_anthropic(settings, system_prompt, messages)
            answer = strip_backticks(normalize_short_answer(raw, lang, duties=duties))
            if on_delta is not None:
                on_delta(answer)
            return answer, "anthropic", ""
        except Exception as exc:  # noqa: BLE001
            return _emit_offline(_fallback_reason(exc))

    return _emit_offline("")
