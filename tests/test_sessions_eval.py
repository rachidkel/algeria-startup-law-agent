"""Tests for per-session web conversations, article proof evidence, and the golden evaluation set."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

from src.agent import StartupLawAgent
from src.config import Settings
from src.web import create_server

import scripts.eval_answers as eval_answers
from scripts.eval_answers import (
    _raw_article_windows,
    build_readable_answers,
    check_articles,
    check_direct_answer,
    check_forbidden_laws,
    check_language_purity,
    check_no_ellipsis,
    check_no_raw_article_text,
    evaluate_items,
    load_golden,
    summarize,
    write_readable_answers,
)


def _offline_agent() -> StartupLawAgent:
    return StartupLawAgent(Settings(provider="offline"))


def _post_json(conn: http.client.HTTPConnection, path: str, payload: dict, cookie: str | None = None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    conn.request("POST", path, body=json.dumps(payload), headers=headers)
    resp = conn.getresponse()
    body = resp.read().decode("utf-8")
    return resp, json.loads(body)


def test_agent_history_is_per_caller() -> None:
    agent = _offline_agent()
    h1: list[dict[str, str]] = []
    h2: list[dict[str, str]] = []

    agent.ask("Can I store my customers' phone numbers on AWS?", history=h1)
    agent.ask("How do I get the startup label and what do I get?", history=h2)

    assert agent.history == []  # shared default history untouched
    assert len(h1) == 2 and len(h2) == 2
    assert h1[0]["content"] != h2[0]["content"]

    # A short follow-up uses its own session's previous question for planning.
    follow = agent.ask("What is the fine?", history=h1)
    fresh = agent.ask("What is the fine?", history=[])
    assert follow.answer != fresh.answer
    assert len(h1) == 4 and len(h2) == 2


def test_web_sessions_are_isolated_by_cookie() -> None:
    server = create_server(agent=_offline_agent(), settings=Settings(provider="offline", web_port=0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[0], server.server_address[1]
    try:
        # Two visitors open the page and receive different HttpOnly session cookies.
        c1 = http.client.HTTPConnection(host, port, timeout=10)
        c1.request("GET", "/")
        r1 = c1.getresponse()
        r1.read()
        cookie_a = r1.getheader("Set-Cookie") or ""
        assert cookie_a.startswith("lexdz_sid=") and "HttpOnly" in cookie_a

        c2 = http.client.HTTPConnection(host, port, timeout=10)
        c2.request("GET", "/office")
        r2 = c2.getresponse()
        r2.read()
        cookie_b = r2.getheader("Set-Cookie") or ""
        assert cookie_b.startswith("lexdz_sid=")
        sid_a = cookie_a.split(";", 1)[0]
        sid_b = cookie_b.split(";", 1)[0]
        assert sid_a != sid_b

        # Visitor A asks about AWS, then a short follow-up in the same session.
        _, a1 = _post_json(c2, "/api/ask", {"question": "Can I store my customers' phone numbers on AWS?"}, sid_a)
        assert a1["mode"] == "offline" and not a1["refused"]
        assert a1["article_evidence"], "expected exact article proof in API response"
        proof = a1["article_evidence"][0]
        assert {"law_code", "article", "body_en", "body_ar", "portal"}.issubset(proof.keys())
        assert any("18-07" in str(item.get("law_code", "")) for item in a1["article_evidence"])
        _, a2 = _post_json(c2, "/api/ask", {"question": "What is the fine?"}, sid_a)

        # Visitor B asks the same follow-up with no previous turn: different answer.
        _, b1 = _post_json(c1, "/api/ask", {"question": "What is the fine?"}, sid_b)
        assert b1["mode"] == "offline"
        assert a2["answer"] != b1["answer"]

        # A call without a cookie still gets its own session cookie back.
        c3 = http.client.HTTPConnection(host, port, timeout=10)
        resp, fresh = _post_json(c3, "/api/ask", {"question": "How do I get the startup label?"})
        assert resp.status == 200
        assert (resp.getheader("Set-Cookie") or "").startswith("lexdz_sid=")
        assert "20-254" in fresh["answer"] or "25-311" in fresh["answer"]

        # Reset only clears that session's history, without error.
        resp, reset = _post_json(c3, "/api/reset", {}, (resp.getheader("Set-Cookie") or "").split(";", 1)[0])
        assert resp.status == 200 and reset["status"] == "reset"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_canonicalize_labels_and_provider_fallback(monkeypatch) -> None:
    import src.llm_client as lc

    mixed = "**من سؤالك:** a\n**ما يجب عليك فعله:** b\n**إذا ما درتوش:** c\n**لقيتها في:** d"
    fixed = lc.canonicalize_labels(mixed, "ary-dz")
    assert "**واش لازم تدير:** b" in fixed
    assert "**إذا ما درتوش:** c" in fixed
    assert fixed.count("**") == 8

    mangled = "`**From your question Yes, selling online requires CNRC.\n**What you must do:** Register.\n**If you don't:** Fine.\n**I got it from:** Law 18-05."
    repaired = lc.canonicalize_labels(mangled, "en")
    assert repaired.startswith("**From your question:** Yes, selling online requires CNRC.")

    agent = StartupLawAgent(Settings(provider="gemini", gemini_api_key="dummy-key"))

    def _boom(*args, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _boom)
    res = agent.ask("Can I store my customers' phone numbers on AWS?", history=[])
    assert res.mode == "offline"
    assert "ANPDP" in res.answer


def test_golden_items_define_semantic_checks_and_task1_variants() -> None:
    items = load_golden()
    assert len(items) >= 37
    for item in items:
        assert item.get("expect_direct"), f"{item['id']} has no expected direct answer"
        if not item.get("expect_refused"):
            assert item.get("expect_articles"), f"{item['id']} has no required articles"
            assert item.get("forbid_articles"), f"{item['id']} has no forbidden articles"
            assert item.get("forbid_laws"), f"{item['id']} has no forbidden laws"

    task1_questions = {
        "I have a customer database, what are my obligations?",
        "J'ai une base de données clients, quelles sont mes obligations ?",
        "لدي قاعدة بيانات زبائن، ما هي التزاماتي؟",
        "عندي قاعدة بيانات الزبائن، واش هي التزاماتي؟",
        "Do I need a DPO for my startup?",
        "Ai-je besoin d'un DPO pour ma startup ?",
        "هل أحتاج إلى مندوب لحماية المعطيات لشركتي الناشئة؟",
        "واش نحتاج مندوب لحماية المعطيات للشركة الناشئة تاعي؟",
        "Do I need to declare my customer database to the ANPDP?",
        "Dois-je déclarer ma base de données clients à l'ANPDP ?",
        "هل يجب التصريح بقاعدة بيانات الزبائن لدى ANPDP؟",
        "واش لازم نصرح بقاعدة بيانات الزبائن لدى ANPDP؟",
    }
    golden_questions = {item["question"] for item in items}
    assert task1_questions <= golden_questions
    for question in task1_questions:
        langs = {item["lang"] for item in items if item["question"] == question}
        assert len(langs) == 1, question


def test_semantic_content_checks_catch_bad_answers() -> None:
    ok, missing = check_direct_answer(
        "**From your question:** It depends on the ANPDP authorization.",
        ["it depends", "anpdp"],
    )
    assert ok and missing == []
    ok, missing = check_direct_answer(
        "**From your question:** It depends on the ANPDP authorization.",
        ["yes"],
    )
    assert not ok and missing == ["yes"]

    missing, forbidden = check_articles(
        "**I got it from:** Law 18-07 (Arts. 44–45, 67).",
        ["44", "45", "67"],
        ["43"],
    )
    assert missing == [] and forbidden == []
    missing, forbidden = check_articles(
        "**If you don't:** Art. 43 breach; Art. 41 bis DPO.",
        ["44"],
        ["43", "41 bis"],
    )
    assert missing == ["44"] and forbidden == ["43", "41 bis"]
    # Oxford-comma lists used by live models must be parsed, not truncated.
    missing, forbidden = check_articles(
        "**I got it from:** Law 18-07, Articles 12, 13, 44, and 67.",
        ["12", "13", "44", "67"],
        [],
    )
    assert missing == [] and forbidden == []
    missing, forbidden = check_articles(
        "**I got it from:** Law 18-07, Articles 12, 13 et 45.",
        ["12", "13", "45"],
        [],
    )
    assert missing == [] and forbidden == []

    assert check_forbidden_laws("Law 18-07 (Art. 38)", ["18-05"]) == []
    assert check_forbidden_laws("Law 18-05 (Art. 8)", ["18-05"]) == ["18-05"]

    assert check_no_ellipsis("A complete answer.")[0] is True
    assert check_no_ellipsis("A truncated answer...")[0] is False

    agent = _offline_agent()
    raw_windows = _raw_article_windows(agent.article_store.all_articles())
    raw_article = next(
        art for art in agent.article_store.all_articles() if len(art.body_en or "") >= 200
    )
    raw_ok, _ = check_no_raw_article_text(
        "**From your question:** " + raw_article.body_en,
        raw_windows,
    )
    assert raw_ok is False
    clean_ok, _ = check_no_raw_article_text(
        "**From your question:** You must declare the database to the ANPDP before processing.",
        raw_windows,
    )
    assert clean_ok is True

    assert check_language_purity("**من سؤالك:** يجب التصريح لدى ANPDP (المادة 41 مكرر).", "ar")[0]
    assert check_language_purity("**من سؤالك:** التصريح (المادة 41 bis).", "ar")[0] is False
    assert check_language_purity("**من سؤالك:** تعيين DPO لدى ANPDP.", "ar")[0] is False
    assert check_language_purity("**من سؤالك:** you must declare to ANPDP.", "ar")[0] is False
    assert check_language_purity("**From your question:** You must declare the database.", "en")[0]
    assert check_language_purity("**From your question:** Vous devez déclarer la base de données.", "en")[0] is False
    assert check_language_purity("**D'après votre question :** Vous devez déclarer la base de données.", "fr")[0]
    assert check_language_purity("**D'après votre question :** You must declare your database.", "fr")[0] is False
    assert check_language_purity("**D'après votre question :** يجب التصريح.", "fr")[0] is False


def test_golden_eval_offline_passes() -> None:
    items = load_golden()
    assert len(items) >= 37
    assert {it["lang"] for it in items} == {"en", "fr", "ar", "ary-dz"}
    assert any(it.get("expect_refused") for it in items)

    agent = _offline_agent()
    results = evaluate_items(agent, items)
    summary = summarize(results)
    failures = [
        (
            r["id"],
            r.get("format_reason"),
            r.get("missing_laws"),
            r.get("missing_direct"),
            r.get("missing_articles"),
            r.get("forbidden_articles_found"),
            r.get("forbidden_laws_found"),
            r.get("purity_reason"),
            r.get("raw_text_reason"),
            r.get("ellipsis_reason"),
            r.get("detected_lang"),
        )
        for r in results
        if not r["ok"]
    ]

    assert summary["format_rate"] == 1.0, failures
    assert summary["language_rate"] == 1.0, failures
    assert summary["refusal_rate"] == 1.0, failures
    assert summary["source_rate"] == 1.0, failures
    assert summary["content_rate"] == 1.0, failures
    assert summary["direct_rate"] == 1.0, failures
    assert summary["article_rate"] == 1.0, failures
    assert summary["purity_rate"] == 1.0, failures
    assert summary["live_rate"] == 1.0, failures
    assert not failures
    assert Path("eval/golden.json").exists()


def test_live_eval_never_reports_offline_fallback_as_passed() -> None:
    item = load_golden()[0]
    results = evaluate_items(_offline_agent(), [item], required_live_provider="gemini")
    row = results[0]
    summary = summarize(results)

    assert row["mode"] == "offline"
    assert row["format_ok"] and row["content_ok"]
    assert row["live_ok"] is False
    assert row["ok"] is False
    assert summary["live_rate"] == 0.0
    assert summary["passed"] == 0
    markdown = build_readable_answers(
        results,
        summary,
        mode="gemini",
        provider="gemini",
        model="gemini-3.5-flash-lite",
        generated_at="2026-12-24 12:00 UTC",
    )
    assert f"## {item['id']} ({item['lang']}) - FAIL" in markdown
    assert "Failed checks:" in markdown
    assert "live provider answer required, got mode: offline" in markdown


def test_readable_answers_file_includes_questions_checks_and_full_answers(tmp_path: Path) -> None:
    item = load_golden()[0]
    results = evaluate_items(_offline_agent(), [item])
    summary = summarize(results)
    out = tmp_path / "gemini_answers.md"
    write_readable_answers(
        out,
        results,
        summary,
        mode="gemini",
        provider="gemini",
        model="gemini-3.5-flash-lite",
        generated_at="2026-12-24 12:00 UTC",
    )
    text = out.read_text(encoding="utf-8")

    assert "# Golden evaluation answers" in text
    assert "Provider: gemini" in text
    assert "Model: gemini-3.5-flash-lite" in text
    assert "Generated: 2026-12-24 12:00 UTC" in text
    assert f"## {item['id']} ({item['lang']}) - PASS" in text
    assert f"**Question ({item['lang']}):** {item['question']}" in text
    assert "**Answer:**" in text
    assert "**From your question:**" in text
    assert "It depends" in text
    assert "Failed checks:" not in text


def test_gemini_eval_without_key_reports_not_run(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    out = tmp_path / "answers.md"
    run_json = tmp_path / "run.json"

    code = eval_answers.main(
        [
            "--mode",
            "gemini",
            "--only",
            "en-aws-phone",
            "--answers-out",
            str(out),
            "--json",
            str(run_json),
            "--strict",
        ]
    )
    captured = capsys.readouterr().out

    assert code == 2
    assert "GEMINI_API_KEY is not configured" in captured
    assert "NOT run" in captured
    assert "no golden answers were tested" in captured
    assert "Evaluation mode:" not in captured
    assert "passed " not in captured
    assert not out.exists()
    assert not run_json.exists()


def test_eval_cli_offline_writes_readable_answers(tmp_path: Path, capsys) -> None:
    out = tmp_path / "offline_answers.md"

    code = eval_answers.main(
        ["--mode", "offline", "--only", "en-aws-phone", "--answers-out", str(out), "--strict"]
    )
    captured = capsys.readouterr().out

    assert code == 0
    assert "passed 1/1" in captured
    assert "Readable answers written to" in captured
    assert out.exists()
    assert "## en-aws-phone (en) - PASS" in out.read_text(encoding="utf-8")
