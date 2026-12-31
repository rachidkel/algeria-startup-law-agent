"""Tests for local wrong-answer feedback, disclaimers, and review docs."""

from __future__ import annotations

import contextlib
import http.client
import json
import threading
from pathlib import Path

from src.agent import StartupLawAgent
from src.config import BASE_DIR, Settings
from src.office_ui import OFFICE_PAGE
from src.web import DEFAULT_FEEDBACK_PATH, HTML_PAGE, create_server

REMOVED_BADGE_LABELS = (
    "Beta - not legal advice",
    "Bêta - pas un avis juridique",
    "نسخة تجريبية - ليست استشارة قانونية",
    "نسخة تجريبية - ماشي استشارة قانونية",
)

FEEDBACK_STORED = {
    "en": "Your question and this answer were stored locally. No name or contact details were collected.",
    "fr": "Votre question et cette réponse ont été enregistrées localement. Aucun nom ni coordonnées n’ont été collectés.",
    "ar": "تم تخزين سؤالك وهذه الإجابة محلياً. لم تُجمع أي أسماء أو بيانات اتصال.",
    "ary-dz": "سؤالك وهذا الجواب تخزّنو محلياً. ما تجمعو حتى أسماء ولا معلومات اتصال.",
}

FEEDBACK_BUTTONS = {
    "en": "Mark as wrong",
    "fr": "Signaler une erreur",
    "ar": "الإبلاغ عن إجابة خاطئة",
    "ary-dz": "بلّغ على جواب غالط",
}


@contextlib.contextmanager
def _running_server(feedback_path: Path, **overrides):
    overrides.setdefault("provider", "offline")
    settings = Settings(web_port=0, **overrides)
    agent = StartupLawAgent(settings)
    server = create_server(agent=agent, settings=settings, feedback_path=feedback_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[0], server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _post_json(conn: http.client.HTTPConnection, path: str, payload):
    conn.request("POST", path, body=json.dumps(payload), headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    body = resp.read().decode("utf-8")
    return resp, json.loads(body)


def test_feedback_api_stores_only_question_and_answer_locally(tmp_path: Path) -> None:
    feedback_path = tmp_path / "local" / "feedback.jsonl"
    with _running_server(feedback_path) as (host, port):
        conn = http.client.HTTPConnection(host, port, timeout=10)
        resp, body = _post_json(
            conn,
            "/api/feedback",
            {
                "question": "  Is this answer wrong?  ",
                "answer": "  **From your question:** No.  ",
                "name": "Alice Example",
                "email": "alice@example.com",
                "phone": "+213000000000",
                "contact": "do-not-store-me",
            },
        )
        assert resp.status == 200
        assert resp.getheader("Set-Cookie") is None
        assert body["status"] == "stored"
        assert body["stored"] is True
        assert "stored locally" in body["message"]
        assert "no name or contact details" in body["message"].lower()

        raw = feedback_path.read_text(encoding="utf-8")
        for secret in ("Alice Example", "alice@example.com", "+213000000000", "do-not-store-me", "127.0.0.1"):
            assert secret not in raw
        lines = raw.splitlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        assert set(record) == {"timestamp", "question", "answer"}
        assert record["question"] == "Is this answer wrong?"
        assert record["answer"] == "**From your question:** No."
        assert record["timestamp"].endswith("Z")

        # Multi-line text is still stored as one JSON object per line.
        resp, _ = _post_json(
            conn,
            "/api/feedback",
            {"question": "line one\nline two", "answer": "answer one\nanswer two"},
        )
        assert resp.status == 200
        lines = feedback_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 2
        second = json.loads(lines[1])
        assert second["question"] == "line one\nline two"
        assert second["answer"] == "answer one\nanswer two"

        # Validation failures never append to the local file.
        bad_payloads = (
            ({"question": "Only a question"}, 400),
            ({"answer": "Only an answer"}, 400),
            ({"question": "   ", "answer": "answer"}, 400),
            ({"question": "question", "answer": "   "}, 400),
            ({"question": 123, "answer": "answer"}, 400),
            ({"question": "question", "answer": ["not", "a", "string"]}, 400),
            ({"question": "q" * 4001, "answer": "answer"}, 400),
            ({"question": "question", "answer": "a" * 20001}, 413),
        )
        for payload, expected in bad_payloads:
            resp, error = _post_json(conn, "/api/feedback", payload)
            assert resp.status == expected, payload
            assert "error" in error
        assert len(feedback_path.read_text(encoding="utf-8").splitlines()) == 2


def test_beta_badge_removed_but_disclaimers_kept_in_both_pages() -> None:
    from src import startup_i18n

    for name, page in (("chat", HTML_PAGE), ("office", OFFICE_PAGE)):
        assert 'id="betaBadge"' not in page, name
        assert "beta-badge" not in page, name
        assert "check-badge" not in page, name
        assert "BETA_LABELS" not in page, name
        assert "setBetaLanguage" not in page, name
        assert "not_legal_advice" not in page, name
        for label in REMOVED_BADGE_LABELS:
            assert label not in page, (name, label)
        assert "Informational only — not legal advice" in page, name
        assert "JORADP" in page, name

    assert not hasattr(startup_i18n, "BETA_LABELS")
    assert not hasattr(startup_i18n, "beta_label")
    for lang in ("en", "fr", "ar", "ary-dz"):
        disclaimer = startup_i18n.text(lang, "final_disclaimer")
        assert "JORADP" in disclaimer, lang
        assert disclaimer.strip(), lang


def test_feedback_hooks_in_both_pages() -> None:
    for name, page in (("chat", HTML_PAGE), ("office", OFFICE_PAGE)):
        assert "/api/feedback" in page, name
        for button in FEEDBACK_BUTTONS.values():
            assert button in page, (name, button)
        for stored in FEEDBACK_STORED.values():
            assert stored in page, (name, stored)

    assert DEFAULT_FEEDBACK_PATH == BASE_DIR / "data" / "feedback.jsonl"
    gitignore = (BASE_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "data/" in gitignore


def test_lawyer_review_checklist_lists_claims_articles_and_honest_statuses() -> None:
    review = (BASE_DIR / "docs" / "lawyer_review.md").read_text(encoding="utf-8")
    for needle in (
        "Art. 41 bis",
        "Art. 43",
        "Art. 44",
        "Art. 45",
        "Deliberation No. 01",
        "24 December 2025",
        "Compared with JORADP",
        "Not compared",
        "Law No. 18-07",
        "Law No. 25-11",
        "Law No. 25-10",
        "Law No. 18-05",
        "Decree 20-254",
        "Decree 25-311",
        "No lawyer has reviewed or approved",
    ):
        assert needle in review, needle

    lines = review.splitlines()

    def row(marker: str) -> str:
        matches = [line for line in lines if marker in line]
        assert matches, marker
        return matches[0]

    assert "41 total" in review and "38 compared with official JORADP texts" in review
    assert "Law 18-07: 20 article records" in review
    dpo = row("**DPO duty:**")
    assert "Art. 41 bis" in dpo and "Compared with JORADP" in dpo
    sensitive_prohibition = row("**Sensitive data prohibition:**")
    assert "Art. 18" in sensitive_prohibition and "Compared with JORADP" in sensitive_prohibition
    sensitive_penalty = row("**Sensitive-data penalty:**")
    assert "Art. 57" in sensitive_penalty and "Compared with JORADP" in sensitive_penalty
    breach = row("**Breach notification:**")
    assert "Art. 43" in breach and "Compared with JORADP" in breach
    cloud = row("**Foreign cloud / cross-border transfers:**")
    assert "Art. 44" in cloud and "Compared with JORADP" in cloud
    derogation = row("**Cross-border derogations:**")
    assert "Art. 45" in derogation and "Compared with JORADP" in derogation
    deliberation = row("Deliberation No. 01 (24 December 2025) defines")
    assert "Not compared" in deliberation and "Compared with JORADP" not in deliberation
    crypto_ban = row("**Crypto / virtual assets ban:**")
    assert "Law 25-10" in crypto_ban and "Art. 6 bis" in crypto_ban
    assert "Compared with JORADP" in crypto_ban
    crypto_penalty = row("**Crypto penalty:**")
    assert "Art. 31 bis" in crypto_penalty and "Compared with JORADP" in crypto_penalty
    for secondary in ("Law 22-09 (5 May 2022) |", "Law 22-18 |", "Law 22-23; Decree 23-197"):
        line = row(secondary)
        assert "Not compared" in line and "Compared with JORADP" not in line


def test_readme_describes_beta_feedback_and_actual_eval_behavior() -> None:
    readme = (BASE_DIR / "README.md").read_text(encoding="utf-8")
    for needle in (
        "Informational only — not legal advice",
        "JORADP",
        "/api/feedback",
        "data/feedback.jsonl",
        "docs/lawyer_review.md",
        "--mode gemini",
        "--answers-out",
        "eval/gemini_answers.md",
        "no automatic Yes/No prefix",
        "136 core",
        "9 Playwright UI smoke tests",
        "145 tests",
        "medical-app",
        "clothing-seller",
        "bakery",
        "37-question golden",
        "37/37 golden questions",
        "--dataset heldout",
        "eval/heldout.json",
        "15 independently written held-out",
        "15/15 held-out questions",
        "eval/gemini_heldout_answers.md",
        "line-2 duties",
        "34 retrieval chunks",
        "37",
        "38",
        "41",
        "25-10",
        "sensitive data",
        "Art. 18",
        "Art. 57",
        "last_reviewed",
        "classifier",
    ):
        assert needle in readme, needle
    for stale in (
        "25 golden",
        "25-question",
        "25/25",
        "46 core",
        "51 tests",
        "57 core",
        "63 tests",
        "90 core",
        "96 tests",
        "94 core",
        "100 tests",
        "95 core",
        "101 tests",
        "97 core",
        "6 Playwright UI smoke tests",
        "103 tests",
        "125 core",
        "133 tests",
        "126 core",
        "134 tests",
        "132 core",
        "140 tests",
        "135 core",
        "8 Playwright UI smoke tests",
        "143 tests",
        "10/37",
        "36 articles",
        "37 article records",
        "34 compared with official",
        "39 article records",
        "36 compared with official",
        "336 articles",
        "readabl e",
    ):
        assert stale not in readme, stale
