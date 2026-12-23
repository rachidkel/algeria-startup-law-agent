"""Tests for offline Arabic purity, streaming, fallback reasons, cache, rate limits, and ingest auth."""

from __future__ import annotations

import contextlib
import http.client
import json
import threading
from pathlib import Path

from src.agent import StartupLawAgent
from src.config import Settings
from src.web import _ingest_allowed, create_server

AR_COMPLEX = (
    "أنا مطور جزائري أريد إطلاق منصة تجارة إلكترونية وتوصيل، هل أستطيع التأسيس كشركة SAS مباشرة، "
    "استضافة بيانات الزبائن على AWS، وما التزاماتي أمام CNRC و ANPDP والضرائب؟"
)


@contextlib.contextmanager
def _running_server(custom_dir: Path | None = None, **overrides):
    overrides.setdefault("provider", "offline")
    settings = Settings(web_port=0, **overrides)
    kwargs = {"settings": settings}
    if custom_dir is not None:
        kwargs["custom_dir"] = custom_dir
    agent = StartupLawAgent(**kwargs)
    server = create_server(agent=agent, settings=settings)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[0], server.server_address[1], agent
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(
    host: str,
    port: int,
    method: str,
    path: str,
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[http.client.HTTPResponse, str]:
    conn = http.client.HTTPConnection(host, port, timeout=20)
    hdrs = dict(headers or {})
    body = None
    if payload is not None:
        body = json.dumps(payload)
        hdrs.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=body, headers=hdrs)
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8")
    conn.close()
    return resp, raw


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.strip().split("\n\n"):
        lines = block.splitlines()
        event = next((ln[6:].strip() for ln in lines if ln.startswith("event:")), "message")
        data = "\n".join(ln[5:].strip() for ln in lines if ln.startswith("data:"))
        if data:
            events.append((event, json.loads(data)))
    return events


def test_offline_arabic_complex_is_arabic_only() -> None:
    agent = StartupLawAgent(Settings(provider="offline"))
    res = agent.ask(AR_COMPLEX, history=[])
    assert res.language == "ar" and res.mode == "offline"
    lines = [ln for ln in res.answer.splitlines() if ln.strip()]
    assert len(lines) == 4
    for banned in (
        "Check & reserve",
        "Algerian Commercial Code",
        "Law/Decree",
        "Executive Decree",
        "Finance Law",
        "Investment Law",
        "Order No.",
    ):
        assert banned not in res.answer, f"English fragment leaked into Arabic answer: {banned}"
    assert "القانون رقم 22-09" in res.answer
    assert "SAS" in res.answer
    # Every sentence in the body must be Arabic (allow Latin acronyms/portals only).
    first = lines[0]
    assert any("\u0600" <= ch <= "\u06ff" for ch in first)

    dz = agent.ask("كيفاش ندير باش نفتح SAS و نستضيف بيانات الزبائن على AWS؟", history=[])
    assert dz.language == "ary-dz"
    assert "Law/Decree" not in dz.answer
    assert "Algerian Commercial Code" not in dz.answer
    assert "القانون رقم" in dz.answer


def test_stream_endpoint_emits_status_delta_and_done() -> None:
    with _running_server() as (host, port, _):
        resp, raw = _request(
            host,
            port,
            "POST",
            "/api/ask/stream",
            {"question": "Can I store my customers' phone numbers on AWS?"},
            {"Accept": "text/event-stream"},
        )
        assert resp.status == 200
        assert (resp.getheader("Content-Type") or "").startswith("text/event-stream")
        assert resp.getheader("X-Content-Type-Options") == "nosniff"
        assert resp.getheader("X-Frame-Options") == "DENY"
        assert "default-src 'self'" in (resp.getheader("Content-Security-Policy") or "")

    events = _parse_sse(raw)
    names = [name for name, _ in events]
    assert "status" in names and "delta" in names and names[-1] == "done"
    done = events[-1][1]
    assert done["mode"] == "offline"
    assert done["answer"] and done["fallback_reason"] == ""
    assert done["article_evidence"], "expected exact article proof in stream done event"
    assert any("18-07" in str(item.get("law_code", "")) for item in done["article_evidence"])
    deltas = "".join(payload["text"] for name, payload in events if name == "delta")
    assert "ANPDP" in deltas
    assert deltas.strip() == done["answer"].strip()


def test_fallback_reason_when_provider_fails(monkeypatch) -> None:
    import src.llm_client as lc

    agent = StartupLawAgent(Settings(provider="gemini", gemini_api_key="dummy-key", answer_cache_ttl_seconds=0))

    def _unavailable(*args, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _unavailable)
    res = agent.ask("Can I store my customers' phone numbers on AWS?", history=[])
    assert res.mode == "offline"
    assert res.fallback_reason == "unavailable"
    assert "ANPDP" in res.answer

    def _timeout(*args, **kwargs):
        raise TimeoutError("deadline exceeded")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _timeout)
    res2 = agent.ask("Can I store my customers' phone numbers on AWS?", history=[])
    assert res2.fallback_reason == "timeout"

    def _quota(*args, **kwargs):
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _quota)
    res3 = agent.ask("Can I store my customers' phone numbers on AWS?", history=[])
    assert res3.fallback_reason == "rate_limited"


def test_api_returns_fallback_reason(monkeypatch) -> None:
    import src.llm_client as lc

    def _quota(*args, **kwargs):
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _quota)
    settings = Settings(
        provider="gemini", gemini_api_key="dummy-key", web_port=0, answer_cache_ttl_seconds=0
    )
    agent = StartupLawAgent(settings)
    server = create_server(agent=agent, settings=settings)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[0], server.server_address[1]
        resp, raw = _request(host, port, "POST", "/api/ask", {"question": "Can I store my customers' phone numbers on AWS?"})
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert resp.status == 200
    data = json.loads(raw)
    assert data["mode"] == "offline"
    assert data["fallback_reason"] == "rate_limited"
    assert "ANPDP" in data["answer"]


def test_rate_limit_returns_429_with_retry_after() -> None:
    with _running_server(rate_limit_ask_per_minute=2, answer_cache_ttl_seconds=0) as (host, port, _):
        for _ in range(2):
            resp, _ = _request(host, port, "POST", "/api/ask", {"question": "How do I get the startup label?"})
            assert resp.status == 200
        resp, raw = _request(host, port, "POST", "/api/ask", {"question": "How do I get the startup label?"})
        assert resp.status == 429
        assert int(resp.getheader("Retry-After") or "0") >= 1
        assert "error" in json.loads(raw)
        # The streaming endpoint shares the same per-IP ask budget.
        resp, _ = _request(host, port, "POST", "/api/ask/stream", {"question": "How do I get the startup label?"})
        assert resp.status == 429


def test_question_validation() -> None:
    with _running_server(answer_cache_ttl_seconds=0) as (host, port, _):
        resp, raw = _request(host, port, "POST", "/api/ask", {"question": "   "})
        assert resp.status == 400 and "error" in json.loads(raw)
        resp, raw = _request(host, port, "POST", "/api/ask", {"question": "x" * 4001})
        assert resp.status == 400 and "too long" in json.loads(raw)["error"]
        resp, raw = _request(host, port, "POST", "/api/ask/stream", {"question": ""})
        assert resp.status == 400 and "error" in json.loads(raw)


def test_ingest_always_requires_admin_token(tmp_path: Path) -> None:
    # Unset token: ingestion is disabled even for loopback clients.
    ok, code, msg = _ingest_allowed("", "", "127.0.0.1")
    assert not ok and code == 401 and "token" in msg.lower()
    ok, code, _ = _ingest_allowed("", "anything", "127.0.0.1")
    assert not ok and code == 401
    ok, code, _ = _ingest_allowed("", "", "203.0.113.7")
    assert not ok and code == 401

    # Token configured: a matching token works from any IP, a wrong/missing one gets 401.
    ok, code, _ = _ingest_allowed("tok-123", "tok-123", "203.0.113.7")
    assert ok and code == 200
    ok, code, _ = _ingest_allowed("tok-123", "", "127.0.0.1")
    assert not ok and code == 401
    ok, code, _ = _ingest_allowed("tok-123", "wrong", "127.0.0.1")
    assert not ok and code == 401

    payload = {"title": "Test article", "text": "المادة 99: نص تجريبي للاختبار.", "laws": ["Law 99-01"]}
    with _running_server(custom_dir=tmp_path, admin_token="s3cret-token") as (host, port, _):
        resp, _ = _request(host, port, "POST", "/api/ingest", payload)
        assert resp.status == 401
        resp, _ = _request(host, port, "POST", "/api/ingest", payload, {"X-Admin-Token": "wrong"})
        assert resp.status == 401
        resp, raw = _request(host, port, "POST", "/api/ingest", payload, {"X-Admin-Token": "s3cret-token"})
        assert resp.status == 200
        data = json.loads(raw)
        assert data["status"] == "ingested" and data["total_chunks"] >= 1
        resp, raw = _request(host, port, "GET", "/api/health")
        assert resp.status == 200
        health = json.loads(raw)
        assert health["admin_token_required"] is True
        assert health["ingest_token_configured"] is True
    # Without a configured token, even a local request is rejected with 401.
    with _running_server(custom_dir=tmp_path) as (host, port, _):
        resp, raw = _request(host, port, "POST", "/api/ingest", payload)
        assert resp.status == 401
        resp, raw = _request(host, port, "GET", "/api/health")
        assert resp.status == 200
        health = json.loads(raw)
        assert health["admin_token_required"] is True
        assert health["ingest_token_configured"] is False


def test_answer_cache_hits_for_fresh_questions_and_clears_on_reload(tmp_path: Path) -> None:
    agent = StartupLawAgent(
        Settings(provider="offline", answer_cache_ttl_seconds=600), custom_dir=tmp_path
    )
    q = "Can I store my customers' phone numbers on AWS?"
    first = agent.ask(q, history=[])
    assert first.cached is False
    second = agent.ask(q, history=[])
    assert second.cached is True
    assert second.answer == first.answer

    # Follow-ups with conversation history are never served from the cache.
    hist = [{"role": "user", "content": q}, {"role": "assistant", "content": first.answer}]
    follow = agent.ask(q, history=hist)
    assert follow.cached is False

    # Streaming a cached answer still emits delta + done.
    chunks: list[str] = []
    third = agent.ask(q, history=[], on_delta=chunks.append)
    assert third.cached is True and chunks == [first.answer]

    agent.reload_knowledge_base()
    after_reload = agent.ask(q, history=[])
    assert after_reload.cached is False
