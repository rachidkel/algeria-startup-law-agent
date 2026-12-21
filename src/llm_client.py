"""LLM provider adapters (Gemini, OpenAI, Anthropic) + Ultra-Concise Grounded Synthesizer."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from .article_store import LegalArticle
from .config import Settings
from .obligations import Duty, select_duties
from .query_planner import QueryPlan
from .retriever import RetrievalResult, tokenize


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
            f"[SOURCE {idx}] ({c.source_file} | status={c.verification_status} | verified={c.last_verified}{sub_note})\n"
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


def _call_gemini_resilient(
    settings: Settings,
    system_prompt: str,
    messages: list[dict[str, str]],
) -> str:
    """Call Gemini, falling back to lighter models on 404/429/503."""
    from dataclasses import replace

    models: list[str] = []
    for name in (settings.gemini_model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash"):
        if name and name not in models:
            models.append(name)

    last_error: Exception | None = None
    for name in models:
        try:
            return _call_gemini(replace(settings, gemini_model=name), system_prompt, messages)
        except Exception as exc:  # noqa: BLE001 - provider errors vary by SDK
            text = str(exc)
            fatal = any(code in text for code in ("401", "403", "API_KEY_INVALID", "PERMISSION_DENIED"))
            last_error = exc
            if fatal:
                raise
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


def _prefer_lang_order(results: list[RetrievalResult], lang: str) -> list[RetrievalResult]:
    """Order retrieved chunks so Arabic chunks appear first for Arabic/Darija queries."""
    if lang in ("ar", "ary-dz"):
        return sorted(
            results,
            key=lambda r: (1 if (r.chunk.doc_id.startswith("ar_") or r.chunk.doc_id.startswith("custom_")) else 0, r.score),
            reverse=True,
        )
    return sorted(
        results,
        key=lambda r: (0 if r.chunk.doc_id.startswith("ar_") else 1, r.score),
        reverse=True,
    )


def _clean_markdown(text: str) -> str:
    """Remove bold/backtick clutter and list prefixes for clean plain-language sentences."""
    text = re.sub(r"^(?:[-*]|\d+\.)\s+", "", text.strip())
    text = text.replace("**", "")
    return text.strip()


def _pick_complete_sentences(content: str, query_text: str, max_sentences: int = 2) -> str:
    """Pick 1-2 complete, high-relevance sentences without mid-sentence '...' cutoffs."""
    q_terms = set(tokenize(query_text, expand=True))
    candidates: list[str] = []
    for raw_line in content.splitlines():
        ln = _clean_markdown(raw_line)
        if len(ln) < 22 or ln.endswith(":"):
            continue
        # Split long lines into complete sentences where possible
        parts = re.split(r"(?<=[.!؟])\s+", ln)
        for p in parts:
            p = p.strip()
            if len(p) >= 20:
                candidates.append(p)

    if not candidates:
        return _clean_markdown(content.strip())

    scored: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(candidates):
        overlap = len(q_terms & set(tokenize(sent, expand=False)))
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
        ar_pool = [r for r in pool if r.chunk.doc_id.startswith(("ar_", "custom_"))]
        for r in ar_pool:
            if r.matched_subquery == sub_text:
                return r
        # Match Arabic chunk by sub_text keyword overlap
        q_terms = set(tokenize(sub_text, expand=True))
        if ar_pool and q_terms:
            best_ar = max(
                ar_pool,
                key=lambda r: len(q_terms & set(tokenize(f"{r.chunk.section} {r.chunk.content}", expand=False))),
            )
            if len(q_terms & set(tokenize(f"{best_ar.chunk.section} {best_ar.chunk.content}", expand=False))) > 0:
                return best_ar

    for res in pool:
        if res.matched_subquery == sub_text:
            return res
    for res in pool:
        if res.chunk.doc_id in sub_domains:
            return res
    return pool[0] if pool else (ordered[0] if ordered else None)


_TEMPLATE_HEADERS = {
    "ar": ("من سؤالك:", "أخذته من:"),
    "ary-dz": ("من سؤالك:", "لقيتها في:"),
    "fr": ("D'après votre question :", "Je l'ai trouvé dans :"),
    "en": ("From your question:", "I got it from:"),
}

_DUTY_HEADERS = {
    "ar": ("ما يجب عليك فعله:", "إذا لم تفعل:"),
    "ary-dz": ("واش لازم تدير:", "إذا ما درتوش:"),
    "fr": ("Ce que vous devez faire :", "Si vous ne le faites pas :"),
    "en": ("What you must do:", "If you don't:"),
}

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
    return " | ".join(cleaned)[:600]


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
) -> str:
    """Force any LLM output into the short 'from your question / must do / if not / source' format."""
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
        if not has_duties:
            out = out[:1] + _duty_lines(duties, lang) + out[1:]
        compact = "\n".join(out).strip()
        if ref_lines and ref_hdr.lower() not in compact.lower():
            compact += f"\n\n**{ref_hdr}** {_refs_text(ref_lines)}"
        return canonicalize_labels(compact, lang)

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
    return "\n".join(lines)


def _synthesize_offline(
    lang: str,
    plan: QueryPlan,
    results: list[RetrievalResult],
    matched_articles: list[LegalArticle],
    intake_questions: list[str],
) -> str:
    """Ultra-short two-part answer: direct reply + exact source."""
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]

    not_found = {
        "ar": "لم أجد نصاً مطابقاً في القاعدة الحالية.",
        "ary-dz": "ما لقيتش نص مطابق في القاعدة الحالية.",
        "fr": "Aucune disposition exacte trouvée dans la base locale.",
        "en": "I could not find an exact match in the local knowledge base.",
    }[lang]
    fallback_refs = "`startup.dz` | `anpdp.dz` | `sidjilcom.cnrc.dz` | `joradp.dz`"

    if not results and not matched_articles:
        return f"**{ans_hdr}** {not_found}\n\n**{ref_hdr}** {fallback_refs}"

    is_ar = lang in ("ar", "ary-dz")
    parts: list[str] = []
    refs: list[str] = []
    portals: list[str] = []

    def _add_ref(label: str = "", portal: str = "") -> None:
        if label and label not in refs:
            refs.append(label)
        if portal and portal not in portals:
            portals.append(portal)

    ordered = _prefer_lang_order(results, lang)
    used_ids: set[str] = set()

    if plan.is_complex and len(plan.sub_queries) >= 2:
        for sq in plan.sub_queries[:3]:
            best = _best_chunk_for_subquery(sq.text, sq.domains, ordered, used_ids, lang)
            if best is None:
                continue
            used_ids.add(best.chunk.chunk_id)
            short = _pick_complete_sentences(best.chunk.content, sq.text, max_sentences=1)
            if short:
                parts.append(short)
            for t in best.chunk.legal_texts[:1]:
                _add_ref(t)
            for p in best.chunk.official_portals[:1]:
                _add_ref("", p)
        for art in matched_articles[:2]:
            _add_ref(f"Law/Decree {art.law_code} (Art. {art.article})", art.portal)
    else:
        # Simple / direct question: 1-2 exact article sentences, then one supporting sentence.
        if matched_articles:
            for art in matched_articles[:2]:
                text = art.body_ar if is_ar else art.body_en
                if text:
                    parts.append(text.strip())
                _add_ref(f"Law/Decree {art.law_code} (Art. {art.article})", art.portal)

        if ordered:
            top_chunk = ordered[0].chunk
            if len(matched_articles) < 2 or top_chunk.doc_id.startswith("custom_"):
                extra = _pick_complete_sentences(top_chunk.content, plan.original_query, max_sentences=1)
                if extra and extra not in parts:
                    parts.append(extra)
            for t in top_chunk.legal_texts[:2]:
                _add_ref(t)
            for p in top_chunk.official_portals[:2]:
                _add_ref("", p)

    body = re.sub(r"\s+", " ", " ".join(p.strip() for p in parts if p.strip())).strip()
    if not body:
        body = not_found
    if len(body) > 650:
        body = body[:647].rsplit(" ", 1)[0] + "..."

    ref_parts = refs[:3]
    if portals:
        ref_parts.append(" | ".join(f"`{p}`" for p in portals[:1]))
    if not ref_parts:
        ref_parts = [fallback_refs]

    duty_limit = 2 if (plan.is_complex and len(plan.sub_queries) >= 3) else 1
    duties = select_duties(plan, matched_articles, limit=duty_limit)
    lines = [f"**{ans_hdr}** {body}", *_duty_lines(duties, lang)]
    if intake_questions:
        lines.append(f"\n**{_SCOPE_HEADERS[lang]}** " + " ".join(intake_questions[:2]))
    lines.append(f"\n**{ref_hdr}** " + " — ".join(ref_parts))

    return "\n".join(lines)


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
) -> tuple[str, str]:
    """Generate an answer using the active LLM provider or ultra-concise offline synthesizer."""
    provider = settings.active_provider()
    if provider == "offline":
        return _synthesize_offline(lang, plan, results, matched_articles, intake_questions), "offline"

    articles_block = format_exact_articles(matched_articles)
    context_block = format_retrieved_context(results)
    intake_hint = ""
    if intake_questions:
        intake_hint = (
            "\nIf scoping context is missing, append one short line '**Quick questions:**' "
            "with at most 2 questions:\n" + "\n".join(intake_questions[:2])
        )

    sub_q_block = "\n".join(
        f"- Sub-question {i}: {sq.text} (domains: {', '.join(sq.domains) or 'general'})"
        for i, sq in enumerate(plan.sub_queries, start=1)
    )
    interactions_block = "\n".join(f"- {it}" for it in plan.interactions) or "None flagged."

    duty_limit = 2 if (plan.is_complex and len(plan.sub_queries) >= 3) else 1
    duties = select_duties(plan, matched_articles, limit=duty_limit)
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
        f"{intake_hint}\n\n"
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
    offline_answer = _synthesize_offline(lang, plan, results, matched_articles, intake_questions)
    if provider == "gemini":
        try:
            return normalize_short_answer(_call_gemini_resilient(settings, system_prompt, messages), lang, duties=duties), "gemini"
        except Exception:  # noqa: BLE001 - provider/network failure
            return offline_answer, "offline"
    if provider == "openai":
        try:
            return normalize_short_answer(_call_openai(settings, system_prompt, messages), lang, duties=duties), "openai"
        except Exception:  # noqa: BLE001
            return offline_answer, "offline"
    if provider == "anthropic":
        try:
            return normalize_short_answer(_call_anthropic(settings, system_prompt, messages), lang, duties=duties), "anthropic"
        except Exception:  # noqa: BLE001
            return offline_answer, "offline"

    return offline_answer, "offline"
