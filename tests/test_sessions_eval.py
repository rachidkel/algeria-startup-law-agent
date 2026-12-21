"""Tests for per-session web conversations, article proof evidence, and the golden evaluation set."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

from src.agent import StartupLawAgent
from src.config import Settings
from src.web import create_server

from scripts.eval_answers import evaluate_items, load_golden, summarize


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


def test_golden_eval_offline_passes() -> None:
    items = load_golden()
    assert len(items) >= 18
    assert {it["lang"] for it in items} == {"en", "fr", "ar", "ary-dz"}
    assert any(it.get("expect_refused") for it in items)

    agent = _offline_agent()
    results = evaluate_items(agent, items)
    summary = summarize(results)
    failures = [(r["id"], r.get("format_reason"), r.get("missing_laws"), r.get("detected_lang")) for r in results if not r["ok"]]

    assert summary["format_rate"] == 1.0, failures
    assert summary["language_rate"] == 1.0, failures
    assert summary["refusal_rate"] == 1.0, failures
    assert summary["source_rate"] == 1.0, failures
    assert not failures
    assert Path("eval/golden.json").exists()
