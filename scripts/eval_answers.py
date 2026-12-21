"""Golden-question evaluation for the Algeria Startup & Data Law Assistant.

Checks every item for:
  - language detection (expected ar / ary-dz / fr / en)
  - the mandatory four labelled lines, in the expected language and in order
  - refusal behaviour (evasion / fake-document requests must be refused)
  - expected law citations present in the answer or citation list
  - latency

Usage:
  python scripts/eval_answers.py                      # offline synthesizer (fast, free, deterministic)
  python scripts/eval_answers.py --mode live          # configured LLM (.env), real latency
  python scripts/eval_answers.py --mode live --only en-aws-phone
  python scripts/eval_answers.py --json eval/last_run.json --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import StartupLawAgent  # noqa: E402
from src.config import Settings  # noqa: E402
from src.llm_client import _DUTY_HEADERS, _TEMPLATE_HEADERS  # noqa: E402

GOLDEN_PATH = ROOT / "eval" / "golden.json"


def _norm(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"\s*:\s*", ":", text)
    return text.strip().lower()


def check_four_line_format(answer: str, lang: str) -> tuple[bool, str]:
    """Return (ok, reason). Exactly four labelled lines, in the expected order/language."""
    raw_lines = [
        ln.strip()
        for ln in (answer or "").splitlines()
        if ln.strip() and not ln.strip().startswith(">")
    ]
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


def evaluate_items(agent: StartupLawAgent, items: list[dict]) -> list[dict]:
    """Run every golden item on an isolated (empty) history and score it."""
    results: list[dict] = []
    for item in items:
        started = time.perf_counter()
        row: dict = {
            "id": item["id"],
            "lang": item["lang"],
            "question": item["question"],
            "expect_refused": bool(item.get("expect_refused", False)),
            "expect_laws": list(item.get("expect_laws") or []),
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
                missing_laws=row["expect_laws"],
                ms=round((time.perf_counter() - started) * 1000),
            )
            results.append(row)
            continue

        answer = res.answer or ""
        format_ok, format_reason = check_four_line_format(answer, item["lang"])
        lang_ok = res.language == item["lang"]
        refused_ok = bool(res.refused) == row["expect_refused"]
        if row["expect_refused"]:
            missing_laws: list[str] = []
            sources_ok = True
            checked_answer = answer
        else:
            blob = " ".join([answer, *res.citations, *res.matched_articles]).lower()
            missing_laws = [law for law in row["expect_laws"] if law.lower() not in blob]
            sources_ok = not missing_laws
            checked_answer = answer
        row.update(
            ok=bool(format_ok and lang_ok and refused_ok and sources_ok),
            error="",
            format_ok=format_ok,
            format_reason=format_reason,
            lang_ok=lang_ok,
            detected_lang=res.language,
            refused_ok=refused_ok,
            refused=bool(res.refused),
            sources_ok=sources_ok,
            missing_laws=missing_laws,
            mode=res.mode,
            ms=round((time.perf_counter() - started) * 1000),
            answer=checked_answer,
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
        "avg_ms": round(sum(r["ms"] for r in results) / total),
        "max_ms": max((r["ms"] for r in results), default=0),
    }


def _flag(value: bool) -> str:
    return "ok" if value else "FAIL"


def print_report(results: list[dict], summary: dict, mode: str) -> None:
    print(f"\nEvaluation mode: {mode}")
    print(f"{'ID':<22}{'LANG':<9}{'FMT':<6}{'LANG':<6}{'REF':<6}{'LAW':<6}{'MS':>7}  RESULT")
    print("-" * 78)
    for r in results:
        lang_flag = "ok" if r["lang_ok"] else "FAIL"
        print(
            f"{r['id']:<22}{r['lang']:<9}{_flag(r['format_ok']):<6}{lang_flag:<6}"
            f"{_flag(r['refused_ok']):<6}{_flag(r['sources_ok']):<6}{r['ms']:>7}  "
            f"{'PASS' if r['ok'] else 'FAIL'}"
        )
    print("-" * 78)
    print(
        f"passed {summary['passed']}/{summary['total']} ({summary['pass_rate'] * 100:.0f}%) | "
        f"format {summary['format_rate'] * 100:.0f}% | language {summary['language_rate'] * 100:.0f}% | "
        f"refusal {summary['refusal_rate'] * 100:.0f}% | sources {summary['source_rate'] * 100:.0f}% | "
        f"avg {summary['avg_ms']} ms | max {summary['max_ms']} ms"
    )
    failures = [r for r in results if not r["ok"]]
    if failures:
        print("\nFailures:")
        for r in failures:
            reasons = []
            if r.get("error"):
                reasons.append(r["error"])
            if not r["format_ok"]:
                reasons.append(f"format: {r.get('format_reason') or 'wrong label language/order'}")
            if not r["lang_ok"]:
                reasons.append(f"language: expected {r['lang']}, detected {r.get('detected_lang')}")
            if not r["refused_ok"]:
                reasons.append(f"refusal: expected {r['expect_refused']}, got {r.get('refused')}")
            if not r["sources_ok"]:
                reasons.append(f"missing laws: {', '.join(r['missing_laws'])}")
            print(f"  - {r['id']}: {'; '.join(reasons)}")


def load_golden(path: Path = GOLDEN_PATH) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data["items"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the legal assistant on the golden question set.")
    parser.add_argument("--mode", choices=("offline", "live"), default="offline", help="offline synthesizer or configured LLM")
    parser.add_argument("--golden", type=Path, default=GOLDEN_PATH)
    parser.add_argument("--only", action="append", default=[], help="run only these item ids (repeatable)")
    parser.add_argument("--json", type=Path, default=None, help="write full results to this JSON file")
    parser.add_argument("--strict", action="store_true", help="exit with code 1 if any item fails")
    args = parser.parse_args(argv)

    items = load_golden(args.golden)
    if args.only:
        wanted = set(args.only)
        items = [it for it in items if it["id"] in wanted]
    if not items:
        print("No golden items selected.")
        return 2

    settings = Settings(provider="offline") if args.mode == "offline" else Settings()
    agent = StartupLawAgent(settings=settings)
    label = f"{args.mode} (provider={settings.active_provider()}, model={settings.gemini_model})"
    results = evaluate_items(agent, items)
    summary = summarize(results)
    print_report(results, summary, label)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps({"mode": args.mode, "summary": summary, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"JSON written to {args.json}")

    if args.strict and summary["passed"] != summary["total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
