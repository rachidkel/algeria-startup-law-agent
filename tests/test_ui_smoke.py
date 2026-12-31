"""Playwright UI smoke tests for the 3D office and text chat (skipped when Playwright/browser is unavailable)."""

from __future__ import annotations

import contextlib
import threading

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
sync_playwright = sync_api.sync_playwright

from src.agent import StartupLawAgent
from src.config import Settings
from src.web import create_server


@contextlib.contextmanager
def _serve(agent: StartupLawAgent | None = None, feedback_path=None, **overrides):
    overrides.setdefault("provider", "offline")
    settings = Settings(web_port=0, **overrides)
    agent = agent or StartupLawAgent(settings)
    kwargs = {"settings": settings}
    if feedback_path is not None:
        kwargs["feedback_path"] = feedback_path
    server = create_server(agent=agent, **kwargs)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        last_error: Exception | None = None
        launched = None
        for kwargs in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
            try:
                launched = p.chromium.launch(headless=True, **kwargs)
                break
            except Exception as exc:  # noqa: BLE001 - pick whichever browser is installed
                last_error = exc
        if launched is None:
            pytest.skip(f"No Playwright Chromium browser available: {last_error}")
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture()
def offline_url():
    with _serve() as url:
        yield url


def test_office_answer_card_sections_and_proof(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(offline_url + "/office", wait_until="domcontentloaded")
        page.wait_for_function("window.__officeReady === true", timeout=30000)
        assert "LexDZ" in page.title()
        page.fill("#input", "Can I store my customers' phone numbers on AWS?")
        page.press("#input", "Enter")
        page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
        page.wait_for_function("document.querySelectorAll('#answerCard .section').length === 4", timeout=10000)
        assert page.locator("#answerCard .section.duty").count() == 1
        assert page.locator("#answerCard .section.risk").count() == 1
        assert page.locator("#answerCard .section.source").count() == 1
        assert "Article summary" in page.locator("#proofBlock summary").inner_text()
        assert page.locator("#proofBlock .proof-item").count() >= 1
        assert page.locator("#answerCard .fallback-note").count() == 0
        assert page.locator("#answerCard").get_attribute("dir") == "ltr"
        box = page.locator("#answerCard").bounding_box()
        assert box and box["x"] >= -1 and box["x"] + box["width"] <= 1281
        assert not errors, errors
    finally:
        ctx.close()


def test_office_arabic_answer_is_rtl_and_arabic_proof(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    page = ctx.new_page()
    try:
        page.goto(offline_url + "/office", wait_until="domcontentloaded")
        page.wait_for_function("window.__officeReady === true", timeout=30000)
        page.fill(
            "#input",
            "أنا مطور جزائري أريد إطلاق منصة تجارة إلكترونية وتوصيل، هل أستطيع التأسيس كشركة SAS مباشرة، "
            "استضافة بيانات الزبائن على AWS، وما التزاماتي أمام CNRC و ANPDP والضرائب؟",
        )
        page.press("#input", "Enter")
        page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
        assert page.locator("#answerCard").get_attribute("dir") == "rtl"
        assert "ملخص المادة" in page.locator("#proofBlock summary").inner_text()
        text = page.locator("#answerBody").inner_text()
        assert "Law/Decree" not in text and "Check & reserve" not in text
        assert "القانون رقم 22-09" in text
    finally:
        ctx.close()


def test_office_mobile_card_is_bottom_sheet_with_office_visible(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(offline_url + "/office", wait_until="domcontentloaded")
        page.wait_for_function("window.__officeReady === true", timeout=30000)
        closed_frame = page.evaluate("window.__officeDebug().cameraFrame")
        page.fill("#input", "How do I get the startup label and what do I get?")
        page.press("#input", "Enter")
        page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
        card = page.locator("#answerCard").bounding_box()
        hud = page.locator("#hud").bounding_box()
        dock = page.locator("#dock").bounding_box()
        assert card and hud and dock
        assert card["height"] <= 844 * 0.46, card
        assert card["y"] > hud["y"] + hud["height"] - 2, (card, hud)
        assert card["y"] + card["height"] <= dock["y"] + 2, (card, dock)
        assert card["x"] >= -1 and card["x"] + card["width"] <= 391
        frame = page.evaluate("window.__officeDebug().cameraFrame")
        # Opening the card shrinks the camera's usable band to the area above the card.
        assert frame["availH"] >= 100, frame
        assert frame["availH"] < closed_frame["availH"], (closed_frame, frame)
        assert frame["topPad"] + frame["availH"] <= card["y"] + 12, (frame, card)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        assert not errors, errors
    finally:
        ctx.close()


def test_text_chat_streams_formatted_answer_with_proof(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1100, "height": 860})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(offline_url + "/chat", wait_until="domcontentloaded")
        assert "LexDZ" in page.title()
        page.fill("#input", "Can I store my customers' phone numbers on AWS?")
        page.click("#sendBtn")
        page.wait_for_selector(".msg.bot:not(.draft) .proof", timeout=15000)
        bot = page.locator(".msg.bot:not(.draft)").last
        assert bot.locator(".msg-body strong").count() == 4
        assert "From your question" in bot.locator(".msg-body").inner_text()
        assert bot.locator(".feedback-btn").count() == 1
        assert "Article summary" in bot.locator(".proof summary").inner_text()
        assert bot.locator(".fallback-note").count() == 0
        badge = page.locator("#modeBadge").inner_text()
        assert "offline" in badge and "article summar" in badge
        assert page.locator("#sendBtn").is_enabled()
        assert not errors, errors
    finally:
        ctx.close()


def test_wrong_answer_feedback_is_stored_in_both_uis(browser, tmp_path) -> None:
    import json

    feedback_path = tmp_path / "feedback.jsonl"
    with _serve(feedback_path=feedback_path) as url:
        ctx = browser.new_context(viewport={"width": 1280, "height": 860})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            # Text chat: wrong-answer feedback in French.
            page.goto(url + "/chat", wait_until="domcontentloaded")
            page.fill("#input", "J'ai une base de données clients, quelles sont mes obligations ?")
            page.press("#input", "Enter")
            page.wait_for_selector(".msg.bot:not(.draft) .proof", timeout=15000)
            bot = page.locator(".msg.bot:not(.draft)").last
            bot.locator(".feedback-btn").click()
            note = bot.locator(".feedback-note")
            note.wait_for(timeout=10000)
            assert "enregistrées localement" in note.inner_text()
            assert "Aucun nom ni coordonnées" in note.inner_text()
            records = [json.loads(line) for line in feedback_path.read_text(encoding="utf-8").splitlines()]
            assert len(records) == 1
            assert set(records[0]) == {"timestamp", "question", "answer"}
            assert records[0]["question"] == "J'ai une base de données clients, quelles sont mes obligations ?"
            assert "41 bis" in records[0]["answer"]

            # 3D office: feedback button in the answer card footer.
            page.goto(url + "/office", wait_until="domcontentloaded")
            page.wait_for_function("window.__officeReady === true", timeout=30000)
            assert not page.locator("#feedbackRow").is_visible()
            page.fill("#input", "Can I store my customers' phone numbers on AWS?")
            page.press("#input", "Enter")
            page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
            assert page.locator("#feedbackRow").is_visible()
            page.locator("#feedbackBtn").click()
            page.wait_for_function(
                "document.getElementById('feedbackNote').textContent.includes('stored locally')",
                timeout=10000,
            )
            assert not page.locator("#feedbackBtn").is_visible()
            records = [json.loads(line) for line in feedback_path.read_text(encoding="utf-8").splitlines()]
            assert len(records) == 2
            assert set(records[1]) == {"timestamp", "question", "answer"}
            assert records[1]["question"] == "Can I store my customers' phone numbers on AWS?"
            assert "ANPDP" in records[1]["answer"]
            assert not errors, errors
        finally:
            ctx.close()


def test_chat_check_my_startup_offline_flow_and_arabic_rtl(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(offline_url + "/chat", wait_until="domcontentloaded")
        assert page.locator("#checkPanel").is_hidden()
        page.click("#checkToggle")
        assert page.locator("#checkPanel").is_visible()
        page.fill("#checkDescription", "I want to launch an online shop selling clothes. Not registered yet.")
        page.click("#checkStartBtn")
        page.wait_for_selector("#checkQuestion:not([hidden])", timeout=15000)
        assert page.locator("#checkQText").inner_text() == "Do you collect personal data, and what kind?"
        assert page.locator("#checkOptions .check-option").count() == 7
        steps = page.locator("#checkSteps li").all_inner_texts()
        assert "Reading your description." in steps
        assert any("fixed questionnaire" in step for step in steps)
        assert "fixed questionnaire" in page.locator("#checkFallback").inner_text()
        page.click('#checkOptions .check-option[data-key="contact"]')
        page.wait_for_selector('#checkOptions .check-option[data-key="abroad_cloud"]', timeout=15000)
        assert "hosted" in page.locator("#checkQText").inner_text()
        page.click('#checkOptions .check-option[data-key="abroad_cloud"]')
        page.wait_for_selector('#checkOptions .check-option[data-key="yes"]', timeout=15000)
        assert "marketing" in page.locator("#checkQText").inner_text()
        page.click('#checkOptions .check-option[data-key="yes"]')
        page.wait_for_selector("#checkChecklist:not([hidden])", timeout=15000)
        assert page.locator("#checkChecklist .check-badge").count() == 0
        assert page.locator("#checkChecklist .check-section > h3").all_inner_texts() == [
            "Applies to you (9)",
            "May apply — ask a lawyer (1)",
            "Not covered (2)",
        ]
        assert page.locator("#checkChecklist .check-facts[open]").count() == 1
        assert page.locator("#checkChecklist .check-facts li").count() == 6
        applies = page.locator("#checkChecklist .check-section-applies .check-item")
        assert applies.count() == 9
        # Uncertain items are grouped under short sub-section titles.
        groups = page.locator("#checkChecklist .check-group")
        assert groups.count() == 1
        assert groups.first.get_attribute("data-group") == "company"
        assert groups.first.locator(".check-group-title").text_content() == "Company and formalities"
        assert page.locator("#checkChecklist .check-item-not_covered .check-field").all_inner_texts()
        first = applies.first
        fields = first.locator(".check-field").all_inner_texts()
        assert len(fields) == 4
        for prefix in ("What to do:", "Why it applies to you:", "If you don't:", "Source:"):
            assert any(field.startswith(prefix) for field in fields), (prefix, fields)
        assert first.locator(".check-src-list li").count() >= 1
        assert "not legal advice" in page.locator("#checkChecklist .check-disclaimer").inner_text().lower()
        assert len(page.locator("#checkSteps li").all_inner_texts()) >= 5

        # Restart clears the panel locally and on the server.
        page.click("#checkRestartBtn")
        page.wait_for_selector("#checkStartBox:not([hidden])", timeout=10000)
        assert page.locator("#checkQuestion").is_hidden()
        assert page.locator("#checkChecklist").is_hidden()
        assert page.locator("#checkDescription").input_value() == ""

        # Arabic business: RTL panel, localized labels and RTL checklist.
        page.fill("#checkDescription", "أريد إطلاق متجر إلكتروني لبيع الملابس عبر الإنترنت")
        page.click("#checkStartBtn")
        page.wait_for_selector("#checkQuestion:not([hidden])", timeout=15000)
        panel = page.locator("#checkPanel")
        assert panel.get_attribute("dir") == "rtl"
        assert panel.get_attribute("lang") == "ar"
        assert page.locator("#checkTitle").inner_text() == "افحص مشروعي الناشئ"
        assert page.locator("#betaBadge, .beta-badge").count() == 0
        assert "معطيات" in page.locator("#checkQText").inner_text()
        page.click("#checkBuildBtn")
        page.wait_for_selector("#checkChecklist:not([hidden])", timeout=15000)
        headings = page.locator("#checkChecklist .check-section > h3").all_inner_texts()
        assert headings[0].startswith("تنطبق عليك (")
        assert headings[2].startswith("غير مشمولة")
        assert page.locator("#checkChecklist .check-badge").count() == 0
        disclaimer_text = page.locator("#checkChecklist .check-disclaimer").inner_text()
        assert "JORADP" in disclaimer_text
        assert "ليست استشارة قانونية" in disclaimer_text
        assert not errors, errors
    finally:
        ctx.close()


def test_office_check_my_startup_panel_steps_bubble_and_qa_handoff(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(offline_url + "/office", wait_until="domcontentloaded")
        page.wait_for_function("window.__officeReady === true", timeout=30000)
        assert page.locator("#checkPanel").is_hidden()
        page.click("#checkToggle")
        assert page.locator("#checkPanel").is_visible()
        page.fill("#checkDescription", "I want to launch an online shop selling clothes. Not registered yet.")
        page.click("#checkStartBtn")
        page.wait_for_selector("#checkQuestion:not([hidden])", timeout=15000)
        assert page.locator("#checkQText").inner_text() == "Do you collect personal data, and what kind?"
        steps = page.locator("#checkSteps li").all_inner_texts()
        assert "Reading your description." in steps
        assert any("fixed questionnaire" in step for step in steps)
        assert "fixed questionnaire" in page.locator("#checkFallback").inner_text()
        # The latest plain-language agent step is mirrored in the 3D office bubble.
        assert page.locator("#bubbleText").inner_text() == "Asking you one question: Personal data collected."
        page.click('#checkOptions .check-option[data-key="contact"]')
        page.wait_for_selector('#checkOptions .check-option[data-key="abroad_cloud"]', timeout=15000)
        assert page.locator("#bubbleText").inner_text() == "Asking you one question: Where data is hosted."
        page.click('#checkOptions .check-option[data-key="abroad_cloud"]')
        page.wait_for_selector('#checkOptions .check-option[data-key="yes"]', timeout=15000)
        page.click('#checkOptions .check-option[data-key="yes"]')
        page.wait_for_selector("#checkChecklist:not([hidden])", timeout=15000)
        assert page.locator("#checkChecklist .check-section > h3").all_inner_texts() == [
            "Applies to you (9)",
            "May apply — ask a lawyer (1)",
            "Not covered (2)",
        ]
        applies = page.locator("#checkChecklist .check-section-applies .check-item")
        assert applies.count() == 9
        groups = page.locator("#checkChecklist .check-group")
        assert groups.count() == 1
        assert groups.first.locator(".check-group-title").text_content() == "Company and formalities"
        assert "Not assessed as applicable from your answers." in page.locator(
            "#checkChecklist .check-item-not_covered"
        ).first.inner_text()
        assert applies.first.locator(".check-field").count() == 4
        assert applies.first.locator(".check-src-list li").count() >= 1
        assert page.locator("#checkChecklist .check-badge").count() == 0
        assert "not legal advice" in page.locator("#checkChecklist .check-disclaimer").inner_text().lower()
        assert page.locator("#bubbleText").inner_text() == "Building your checklist from the local legal texts."
        box = page.locator("#checkPanel").bounding_box()
        assert box and box["x"] >= -1 and box["x"] + box["width"] <= 1281
        assert box["y"] >= -1 and box["y"] + box["height"] <= 901

        # Asking a normal question closes the check panel and shows the answer card.
        page.fill("#input", "Can I store my customers' phone numbers on AWS?")
        page.click("#sendBtn")
        page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
        assert page.locator("#checkPanel").is_hidden()
        assert page.locator("#answerCard").is_visible()
        assert not errors, errors

        # Reopening restores the last checklist; the two side panels never overlap.
        page.click("#checkToggle")
        page.wait_for_selector("#checkPanel:not([hidden])", timeout=5000)
        assert page.locator("#checkChecklist").is_visible()
        assert page.locator("#answerCard").is_hidden()
        page.click("#checkClose")
        assert page.locator("#checkPanel").is_hidden()
        assert not errors, errors
    finally:
        ctx.close()


def test_beta_badge_gone_and_disclaimers_present_on_both_pages(browser, offline_url) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        # Text chat: no badge before or after a French answer; disclaimer stays visible.
        page.goto(offline_url + "/chat", wait_until="domcontentloaded")
        assert page.locator("#betaBadge, .beta-badge, .check-badge").count() == 0
        disclaimer = page.locator(".disclaimer")
        assert disclaimer.is_visible()
        text = disclaimer.inner_text()
        assert "Informational only" in text
        assert "not legal advice" in text
        assert "JORADP" in text
        page.fill("#input", "J'ai une base de données clients, quelles sont mes obligations ?")
        page.press("#input", "Enter")
        page.wait_for_selector(".msg.bot:not(.draft) .proof", timeout=15000)
        assert page.locator("#betaBadge, .beta-badge").count() == 0
        assert disclaimer.is_visible()

        # 3D office: no badge, and the answer card keeps its disclaimer.
        page.goto(offline_url + "/office", wait_until="domcontentloaded")
        page.wait_for_function("window.__officeReady === true", timeout=30000)
        assert page.locator("#betaBadge, .beta-badge, .check-badge").count() == 0
        page.fill("#input", "Can I store my customers' phone numbers on AWS?")
        page.press("#input", "Enter")
        page.wait_for_selector("#answerCard.show .section.answer", timeout=15000)
        assert page.locator("#betaBadge, .beta-badge").count() == 0
        note = page.locator("#answerCard .card-note")
        assert note.is_visible()
        note_text = note.inner_text()
        assert "Informational only" in note_text
        assert "not legal advice" in note_text
        assert "JORADP" in note_text
        assert not errors, errors
    finally:
        ctx.close()


def test_fallback_notice_in_chat_and_office(browser, monkeypatch) -> None:
    import src.llm_client as lc

    def _boom(*args, **kwargs):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(lc, "_call_gemini_resilient", _boom)
    overrides = {"provider": "gemini", "gemini_api_key": "dummy-key", "answer_cache_ttl_seconds": 0}
    settings = Settings(web_port=0, **overrides)
    agent = StartupLawAgent(settings)
    with _serve(agent=agent, **overrides) as url:
        ctx = browser.new_context(viewport={"width": 1280, "height": 860})
        page = ctx.new_page()
        try:
            page.goto(url + "/chat", wait_until="domcontentloaded")
            page.fill("#input", "Can I store my customers' phone numbers on AWS?")
            page.press("#input", "Enter")
            page.wait_for_selector(".msg.bot:not(.draft) .fallback-note", timeout=15000)
            note = page.locator(".msg.bot:not(.draft) .fallback-note").last
            assert note.get_attribute("data-fallback") == "unavailable"
            assert "offline fallback" in page.locator("#modeBadge").inner_text()

            page.goto(url + "/office", wait_until="domcontentloaded")
            page.wait_for_function("window.__officeReady === true", timeout=30000)
            page.fill("#input", "Can I store my customers' phone numbers on AWS?")
            page.press("#input", "Enter")
            page.wait_for_selector("#answerCard.show .fallback-note", timeout=15000)
            assert page.locator("#answerCard .fallback-note").get_attribute("data-fallback") == "unavailable"
            assert page.locator("#answerCard .section.answer").count() == 1
            assert "Offline fallback" in page.locator("#answerMeta").inner_text()
        finally:
            ctx.close()
