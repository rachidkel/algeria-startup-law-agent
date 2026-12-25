"""Golden-question evaluation for the Algeria Startup & Data Law Assistant.

Checks every item for:
  - language detection (expected ar / ary-dz / fr / en)
  - the mandatory four labelled lines, in the expected language and in order
  - refusal behaviour (evasion / fake-document requests must be refused)
  - expected law and article citations present; unrelated ones absent
  - expected direct answer in line 1, no ellipsis, no raw article paste, one language
  - latency, and for live runs that the model actually answered (no offline fallback)

Usage:
  python scripts/eval_answers.py                      # offline synthesizer (fast, free, deterministic)
  python scripts/eval_answers.py --mode gemini --answers-out eval/gemini_answers.md
  python scripts/eval_answers.py --mode gemini --only en-aws-phone --strict
  python scripts/eval_answers.py --mode live          # configured LLM (.env), real latency
  python scripts/eval_answers.py --json eval/last_run.json --strict

If GEMINI_API_KEY (or any live provider key in --mode live) is missing, the script
prints that the live run was NOT executed and exits with code 2 without writing a
report or answers file, so an offline answer is never reported as live-tested.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import StartupLawAgent  # noqa: E402
from src.arabic_nlp import (  # noqa: E402
    expand_article_ids,
    find_article_mentions,
    find_law_mentions,
    normalize_arabic_and_latin,
)
from src.config import Settings  # noqa: E402
from src.llm_client import _DUTY_HEADERS, _TEMPLATE_HEADERS  # noqa: E402

GOLDEN_PATH = ROOT / "eval" / "golden.json"

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9&'\-.]*")

# Latin acronyms, portal names and legal form names allowed inside Arabic/Darija answers.
_ALLOWED_LATIN_TOKENS = {
    "anpdp", "cnrc", "dgi", "aws", "gcp", "azure", "sas", "spas", "spasu",
    "ifu", "ibs", "irg", "nif", "nis", "cnas", "casnos", "aapi", "eurl", "sarl", "spa",
    "startup", "startup.dz", "espace-rt.anpdp.dz", "joradp.dz", "www.joradp.dz",
    "anae.dz", "com.dz", "auto-entrepreneur", "scale-up", "scaleup", "r&d",
    "label", "e-commerce", "https", "http", "www",
}

# Distinctive function words/legal words used to detect a mixed-language sentence.
_FRENCH_MARKERS = {
    "vous", "votre", "devez", "les", "des", "une", "pour", "avec", "dans", "pas",
    "que", "qui", "cette", "aux", "du", "au", "est", "sont", "je", "il", "elle",
    "doit", "doivent", "sans", "chaque", "donnees", "personnelles", "declarer",
    "loi", "decret", "conformement", "selon", "mais", "ou", "sur",
}
_ENGLISH_MARKERS = {
    "the", "and", "you", "your", "must", "what", "with", "from", "got", "this",
    "that", "are", "is", "to", "of", "for", "should", "only", "before", "can",
    "do", "not", "if", "have", "has", "their", "they", "which", "would", "about",
    "more", "than", "when", "where", "will", "may",
}


def _content_norm(text: str) -> str:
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


def _norm(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"\s*:\s*", ":", text)
    return text.strip().lower()


def _answer_lines(answer: str) -> list[str]:
    return [
        ln.strip()
        for ln in (answer or "").splitlines()
        if ln.strip() and not ln.strip().startswith(">")
    ]


def _label_fragments(text: str) -> str:
    return _content_norm(text).strip(" :")


_OUR_HEADERS = {
    lang: tuple(_TEMPLATE_HEADERS[lang]) + tuple(_DUTY_HEADERS[lang])
    for lang in _TEMPLATE_HEADERS
}
_FOREIGN_LABEL_FRAGMENTS: dict[str, tuple[str, ...]] = {}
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
    _FOREIGN_LABEL_FRAGMENTS[_lang] = tuple(_others)


def check_four_line_format(answer: str, lang: str) -> tuple[bool, str]:
    """Return (ok, reason). Exactly four labelled lines, in the expected order/language."""
    raw_lines = _answer_lines(answer)
    if len(raw_lines) != 4:
        return False, f"expected 4 lines, got {len(raw_lines)}"
    if lang not in _TEMPLATE_HEADERS or lang not in _DUTY_HEADERS:
        return False, f"no label table for language {lang}"
    ans_hdr, ref_hdr = _TEMPLATE_HEADERS[lang]
    must_hdr, if_hdr = _DUTY_HEADERS[lang]
    expected = [_norm(x) for x in (ans_hdr, must_hdr, if_hdr, ref_hdr)]
    for idx, (line, label) in enumerate(zip(raw_lines, expected), start=1):
        if not _norm(line).startswith(label):
            return False, f"line {idx} does not start with '{label}': {line[:60]!r}"
    if not all(len(ln) > 30 for ln in raw_lines):
        return False, "one of the four lines is nearly empty"
    return True, ""


def check_direct_answer(answer: str, expected_phrases: list[str]) -> tuple[bool, list[str]]:
    """Every expected direct-answer phrase must appear in the first (direct) line."""
    lines = _answer_lines(answer)
    direct = _content_norm(lines[0] if lines else "")
    missing = [
        phrase
        for phrase in expected_phrases
        if _content_norm(phrase) not in direct
    ]
    return not missing, missing


def check_articles(
    answer: str,
    expected_articles: list[str],
    forbidden_articles: list[str],
) -> tuple[list[str], list[str]]:
    """Return (missing required articles, forbidden articles found) from the answer text."""
    cited = {article for _, _, article in find_article_mentions(answer or "")}
    norm_answer = _content_norm(answer or "")

    missing: list[str] = []
    for article in expected_articles:
        if not re.search(r"\d", article):
            if _content_norm(article) not in norm_answer:
                missing.append(article)
            continue
        if not expand_article_ids([article]) <= cited:
            missing.append(article)

    found_forbidden: list[str] = []
    for article in forbidden_articles:
        if not re.search(r"\d", article):
            if _content_norm(article) in norm_answer:
                found_forbidden.append(article)
            continue
        if expand_article_ids([article]) & cited:
            found_forbidden.append(article)
    return missing, found_forbidden


def check_forbidden_laws(answer: str, forbidden_laws: list[str]) -> list[str]:
    cited_laws = {code for _, _, code in find_law_mentions(answer or "")}
    return [law for law in forbidden_laws if law in cited_laws]


def check_no_ellipsis(answer: str) -> tuple[bool, str]:
    if "..." in (answer or "") or "…" in (answer or ""):
        return False, "answer contains an ellipsis"
    return True, ""


def _raw_article_windows(articles: list, size: int = 110) -> set[str]:
    windows: set[str] = set()
    for art in articles:
        for body in (getattr(art, "body_en", ""), getattr(art, "body_ar", "")):
            norm = _content_norm(body or "")
            if len(norm) < size:
                continue
            for idx in range(len(norm) - size + 1):
                windows.add(norm[idx : idx + size])
    return windows


def check_no_raw_article_text(answer: str, raw_windows: set[str], size: int = 110) -> tuple[bool, str]:
    """Refuse answers that copy a long verbatim run from an article body."""
    if not raw_windows:
        return True, ""
    for line in _answer_lines(answer):
        norm = _content_norm(line)
        if len(norm) < size:
            continue
        for idx in range(len(norm) - size + 1):
            if norm[idx : idx + size] in raw_windows:
                return False, "line copies a long verbatim run of raw article text"
    return True, ""


def check_language_purity(answer: str, lang: str) -> tuple[bool, str]:
    """Return (ok, reason) when the answer uses only the expected language."""
    text = answer or ""
    norm = _content_norm(text)
    if lang in ("ar", "ary-dz"):
        if not _ARABIC_RE.search(text):
            return False, "no Arabic script found"
        if re.search(r"\bbis\b", text, re.IGNORECASE) or re.search(r"\bDPO\b", text):
            return False, "Arabic/Darija answer contains forbidden Latin term (bis/DPO)"
        unknown: list[str] = []
        for token in _LATIN_TOKEN_RE.findall(text):
            low = token.lower().strip(".")
            if low and low not in _ALLOWED_LATIN_TOKENS and token not in unknown:
                unknown.append(token)
        if unknown:
            return False, f"Latin words in Arabic/Darija answer: {', '.join(unknown[:5])}"
        return True, ""

    if _ARABIC_RE.search(text):
        return False, "Arabic script in non-Arabic answer"
    for fragment in _FOREIGN_LABEL_FRAGMENTS.get(lang, ()):
        if fragment and fragment in norm:
            return False, f"foreign label fragment present: {fragment!r}"
    markers = _FRENCH_MARKERS if lang == "en" else _ENGLISH_MARKERS
    words = re.findall(r"[a-z]+", norm)
    found = sorted({word for word in words if word in markers})
    if len(found) >= 2:
        return False, f"mixed-language markers: {', '.join(found[:5])}"
    return True, ""


def evaluate_items(
    agent: StartupLawAgent,
    items: list[dict],
    *,
    required_live_provider: str | None = None,
) -> list[dict]:
    """Run every golden item on an isolated (empty) history and score it.

    When ``required_live_provider`` is set (e.g. ``"gemini"``), non-refusal rows
    must really be generated by that live provider. A provider outage that falls
    back to the offline synthesizer is reported as a failed row, never as a pass.
    """
    results: list[dict] = []
    store = getattr(agent, "article_store", None)
    raw_windows = _raw_article_windows(store.all_articles()) if store is not None else set()
    for item in items:
        started = time.perf_counter()
        row: dict = {
            "id": item["id"],
            "lang": item["lang"],
            "question": item["question"],
            "expect_refused": bool(item.get("expect_refused", False)),
            "expect_laws": list(item.get("expect_laws") or []),
            "expect_direct": list(item.get("expect_direct") or []),
            "expect_articles": list(item.get("expect_articles") or []),
            "forbid_articles": list(item.get("forbid_articles") or []),
            "forbid_laws": list(item.get("forbid_laws") or []),
        }
        try:
            res = agent.ask(item["question"], history=[])
        except Exception as exc:  # noqa: BLE001 - report provider/network failures as failed rows
            row.update(
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
                format_ok=False,
                lang_ok=False,
                refused_ok=False,
                sources_ok=False,
                content_ok=False,
                direct_ok=False,
                articles_ok=False,
                ellipsis_ok=False,
                raw_text_ok=False,
                purity_ok=False,
                live_ok=required_live_provider is None,
                fallback_reason="",
                missing_laws=row["expect_laws"],
                missing_direct=row["expect_direct"],
                missing_articles=row["expect_articles"],
                forbidden_articles_found=[],
                forbidden_laws_found=[],
                ms=round((time.perf_counter() - started) * 1000),
            )
            results.append(row)
            continue

        answer = res.answer or ""
        visible_answer = "\n".join(_answer_lines(answer))
        format_ok, format_reason = check_four_line_format(answer, item["lang"])
        lang_ok = res.language == item["lang"]
        refused_ok = bool(res.refused) == row["expect_refused"]
        if row["expect_refused"]:
            missing_laws: list[str] = []
        else:
            blob = " ".join([answer, *res.citations, *res.matched_articles]).lower()
            missing_laws = [law for law in row["expect_laws"] if law.lower() not in blob]

        direct_ok, missing_direct = check_direct_answer(visible_answer, row["expect_direct"])
        missing_articles, forbidden_articles_found = check_articles(
            visible_answer, row["expect_articles"], row["forbid_articles"]
        )
        forbidden_laws_found = check_forbidden_laws(visible_answer, row["forbid_laws"])
        articles_ok = not missing_articles and not forbidden_articles_found
        sources_ok = not missing_laws and not forbidden_laws_found
        ellipsis_ok, ellipsis_reason = check_no_ellipsis(answer)
        raw_text_ok, raw_text_reason = check_no_raw_article_text(visible_answer, raw_windows)
        purity_ok, purity_reason = check_language_purity(visible_answer, item["lang"])
        content_ok = bool(direct_ok and articles_ok and ellipsis_ok and raw_text_ok and purity_ok)
        fallback_reason = getattr(res, "fallback_reason", "")
        if required_live_provider is None:
            live_ok = True
        else:
            live_ok = (
                not fallback_reason
                and (
                    res.mode == required_live_provider
                    or (bool(res.refused) and res.mode == "guardrail_refusal")
                )
            )
        row.update(
            ok=bool(format_ok and lang_ok and refused_ok and sources_ok and content_ok and live_ok),
            error="",
            format_ok=format_ok,
            format_reason=format_reason,
            lang_ok=lang_ok,
            detected_lang=res.language,
            refused_ok=refused_ok,
            refused=bool(res.refused),
            sources_ok=sources_ok,
            missing_laws=missing_laws,
            forbidden_laws_found=forbidden_laws_found,
            content_ok=content_ok,
            direct_ok=direct_ok,
            missing_direct=missing_direct,
            articles_ok=articles_ok,
            missing_articles=missing_articles,
            forbidden_articles_found=forbidden_articles_found,
            ellipsis_ok=ellipsis_ok,
            ellipsis_reason=ellipsis_reason,
            raw_text_ok=raw_text_ok,
            raw_text_reason=raw_text_reason,
            purity_ok=purity_ok,
            purity_reason=purity_reason,
            live_ok=live_ok,
            fallback_reason=fallback_reason,
            mode=res.mode,
            cached=bool(getattr(res, "cached", False)),
            citations=list(res.citations),
            portals=list(res.portals),
            matched_articles=list(res.matched_articles),
            unverified_citations=list(res.unverified_citations),
            ms=round((time.perf_counter() - started) * 1000),
            answer=answer,
        )
        results.append(row)
    return results


def summarize(results: list[dict]) -> dict:
    total = len(results) or 1
    passed = sum(1 for r in results if r["ok"])
    return {
        "total": len(results),
        "passed": passed,
        "pass_rate": round(passed / total, 3),
        "format_rate": round(sum(1 for r in results if r["format_ok"]) / total, 3),
        "language_rate": round(sum(1 for r in results if r["lang_ok"]) / total, 3),
        "refusal_rate": round(sum(1 for r in results if r["refused_ok"]) / total, 3),
        "source_rate": round(sum(1 for r in results if r["sources_ok"]) / total, 3),
        "content_rate": round(sum(1 for r in results if r.get("content_ok")) / total, 3),
        "direct_rate": round(sum(1 for r in results if r.get("direct_ok")) / total, 3),
        "article_rate": round(sum(1 for r in results if r.get("articles_ok")) / total, 3),
        "purity_rate": round(sum(1 for r in results if r.get("purity_ok")) / total, 3),
        "live_rate": round(sum(1 for r in results if r.get("live_ok", True)) / total, 3),
        "avg_ms": round(sum(r["ms"] for r in results) / total),
        "max_ms": max((r["ms"] for r in results), default=0),
    }


def _flag(value: bool) -> str:
    return "ok" if value else "FAIL"


def _failure_reasons(row: dict) -> list[str]:
    reasons: list[str] = []
    if row.get("error"):
        reasons.append(row["error"])
    if not row.get("format_ok"):
        reasons.append(f"format: {row.get('format_reason') or 'wrong label language/order'}")
    if not row.get("lang_ok"):
        reasons.append(f"language: expected {row['lang']}, detected {row.get('detected_lang')}")
    if not row.get("refused_ok"):
        reasons.append(f"refusal: expected {row['expect_refused']}, got {row.get('refused')}")
    if not row.get("sources_ok"):
        if row.get("missing_laws"):
            reasons.append(f"missing laws: {', '.join(row['missing_laws'])}")
        if row.get("forbidden_laws_found"):
            reasons.append(f"unrelated laws present: {', '.join(row['forbidden_laws_found'])}")
    if not row.get("direct_ok"):
        reasons.append(f"direct answer missing: {', '.join(row.get('missing_direct') or [])}")
    if not row.get("articles_ok"):
        if row.get("missing_articles"):
            reasons.append(f"missing articles: {', '.join(row['missing_articles'])}")
        if row.get("forbidden_articles_found"):
            reasons.append(f"unrelated articles present: {', '.join(row['forbidden_articles_found'])}")
    if not row.get("ellipsis_ok"):
        reasons.append(f"ellipsis: {row.get('ellipsis_reason')}")
    if not row.get("raw_text_ok"):
        reasons.append(f"raw text: {row.get('raw_text_reason')}")
    if not row.get("purity_ok"):
        reasons.append(f"mixed language: {row.get('purity_reason')}")
    if row.get("live_ok") is False:
        if row.get("fallback_reason"):
            reasons.append(f"live provider failed and fell back: {row['fallback_reason']}")
        else:
            reasons.append(f"live provider answer required, got mode: {row.get('mode')}")
    return reasons


def print_report(results: list[dict], summary: dict, mode: str) -> None:
    print(f"\nEvaluation mode: {mode}")
    print(f"{'ID':<22}{'LANG':<9}{'FMT':<6}{'LANG':<6}{'REF':<6}{'LAW':<6}{'CONT':<6}{'MS':>7}  RESULT")
    print("-" * 84)
    for r in results:
        lang_flag = "ok" if r["lang_ok"] else "FAIL"
        print(
            f"{r['id']:<22}{r['lang']:<9}{_flag(r['format_ok']):<6}{lang_flag:<6}"
            f"{_flag(r['refused_ok']):<6}{_flag(r['sources_ok']):<6}{_flag(r.get('content_ok')):<6}"
            f"{r['ms']:>7}  {'PASS' if r['ok'] else 'FAIL'}"
        )
    print("-" * 84)
    print(
        f"passed {summary['passed']}/{summary['total']} ({summary['pass_rate'] * 100:.0f}%) | "
        f"format {summary['format_rate'] * 100:.0f}% | language {summary['language_rate'] * 100:.0f}% | "
        f"refusal {summary['refusal_rate'] * 100:.0f}% | sources {summary['source_rate'] * 100:.0f}% | "
        f"content {summary['content_rate'] * 100:.0f}% | live {summary.get('live_rate', 1.0) * 100:.0f}% | "
        f"avg {summary['avg_ms']} ms | max {summary['max_ms']} ms"
    )
    failures = [r for r in results if not r["ok"]]
    if failures:
        print("\nFailures:")
        for r in failures:
            print(f"  - {r['id']}: {'; '.join(_failure_reasons(r))}")


def load_golden(path: Path = GOLDEN_PATH) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data["items"])


def build_readable_answers(
    results: list[dict],
    summary: dict,
    *,
    mode: str,
    provider: str,
    model: str,
    generated_at: str | None = None,
) -> str:
    """Render a readable Markdown file with the question, checks and full answer for each item."""
    stamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Golden evaluation answers",
        "",
        f"- Mode: {mode}",
        f"- Provider: {provider}",
        f"- Model: {model}",
        f"- Generated: {stamp}",
        f"- Result: {summary['passed']}/{summary['total']} passed ({summary['pass_rate'] * 100:.0f}%) | "
        f"format {summary['format_rate'] * 100:.0f}% | language {summary['language_rate'] * 100:.0f}% | "
        f"refusal {summary['refusal_rate'] * 100:.0f}% | sources {summary['source_rate'] * 100:.0f}% | "
        f"content {summary.get('content_rate', 0) * 100:.0f}% | live {summary.get('live_rate', 1.0) * 100:.0f}%",
        "",
        "> Answers are shown as returned by the assistant. They are legal information, not legal advice.",
        "",
    ]
    for r in results:
        status = "PASS" if r["ok"] else "FAIL"
        lines.extend(
            [
                f"## {r['id']} ({r['lang']}) - {status}",
                "",
                f"**Question ({r['lang']}):** {r['question']}",
                "",
            ]
        )
        meta = [
            f"detected language: {r.get('detected_lang') or r['lang']}",
            f"refused: {'yes' if r.get('refused') else 'no'}",
            f"mode: {r.get('mode') or 'error'}",
            f"{r.get('ms', 0)} ms",
        ]
        if r.get("fallback_reason"):
            meta.append(f"fallback: {r['fallback_reason']}")
        if r.get("cached"):
            meta.append("cached")
        lines.append("- " + " | ".join(meta))
        reasons = _failure_reasons(r) if not r.get("ok") else []
        if reasons:
            lines.append("- Failed checks: " + "; ".join(reasons))
        if r.get("matched_articles"):
            lines.append("- Matched articles: " + ", ".join(r["matched_articles"]))
        if r.get("unverified_citations"):
            lines.append("- Unverified citations: " + ", ".join(r["unverified_citations"]))
        lines.extend(["", "**Answer:**", "", (r.get("answer") or "(no answer)").strip(), ""])
    return "\n".join(lines).rstrip() + "\n"


def write_readable_answers(
    path: Path,
    results: list[dict],
    summary: dict,
    *,
    mode: str,
    provider: str,
    model: str,
    generated_at: str | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        build_readable_answers(
            results,
            summary,
            mode=mode,
            provider=provider,
            model=model,
            generated_at=generated_at,
        ),
        encoding="utf-8",
    )
    return path


def _display_model(settings: Settings, provider: str) -> str:
    if provider == "gemini":
        return settings.gemini_model
    if provider == "openai":
        return settings.openai_model
    if provider == "anthropic":
        return settings.anthropic_model
    return "offline synthesizer"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the legal assistant on the golden question set.")
    parser.add_argument(
        "--mode",
        choices=("offline", "live", "gemini"),
        default="offline",
        help="offline synthesizer, configured live LLM, or Gemini only",
    )
    parser.add_argument("--golden", type=Path, default=GOLDEN_PATH)
    parser.add_argument("--only", action="append", default=[], help="run only these item ids (repeatable)")
    parser.add_argument("--json", type=Path, default=None, help="write full results to this JSON file")
    parser.add_argument("--answers-out", type=Path, default=None, help="write readable Markdown answers to this file")
    parser.add_argument("--strict", action="store_true", help="exit with code 1 if any item fails")
    args = parser.parse_args(argv)

    items = load_golden(args.golden)
    if args.only:
        wanted = set(args.only)
        items = [it for it in items if it["id"] in wanted]
    if not items:
        print("No golden items selected.")
        return 2

    required_live: str | None
    if args.mode == "offline":
        settings = Settings(provider="offline")
        required_live = None
    elif args.mode == "gemini":
        settings = Settings(provider="gemini", gemini_api_key=os.getenv("GEMINI_API_KEY", ""))
        if not settings.gemini_api_key:
            print(
                "GEMINI_API_KEY is not configured. Live Gemini evaluation was NOT run; "
                "no golden answers were tested."
            )
            return 2
        required_live = "gemini"
    else:
        settings = Settings()
        provider = settings.active_provider()
        if provider == "offline":
            print(
                "No live API key is configured (GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY). "
                "Live evaluation was NOT run; no golden answers were tested."
            )
            return 2
        required_live = provider

    agent = StartupLawAgent(settings=settings)
    provider = settings.active_provider()
    model = _display_model(settings, provider)
    label = f"{args.mode} (provider={provider}, model={model})"
    results = evaluate_items(agent, items, required_live_provider=required_live)
    summary = summarize(results)
    print_report(results, summary, label)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps({"mode": args.mode, "summary": summary, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"JSON written to {args.json}")

    if args.answers_out:
        write_readable_answers(
            args.answers_out,
            results,
            summary,
            mode=args.mode,
            provider=provider,
            model=model,
        )
        print(f"Readable answers written to {args.answers_out}")

    if args.strict and summary["passed"] != summary["total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
