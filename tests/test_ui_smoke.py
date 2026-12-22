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
def _serve(agent: StartupLawAgent | None = None, **overrides):
    overrides.setdefault("provider", "offline")
    settings = Settings(web_port=0, **overrides)
    agent = agent or StartupLawAgent(settings)
    server = create_server(agent=agent, settings=settings)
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
        assert "Exact article text" in page.locator("#proofBlock summary").inner_text()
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
        assert "نص المادة الكامل" in page.locator("#proofBlock summary").inner_text()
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
        page.goto(offline_url + "/", wait_until="domcontentloaded")
        assert "LexDZ" in page.title()
        page.fill("#input", "Can I store my customers' phone numbers on AWS?")
        page.click("#sendBtn")
        page.wait_for_selector(".msg.bot:not(.draft) .proof", timeout=15000)
        bot = page.locator(".msg.bot:not(.draft)").last
        assert bot.locator(".msg-body strong").count() == 4
        assert "From your question" in bot.locator(".msg-body").inner_text()
        assert "Exact article text" in bot.locator(".proof summary").inner_text()
        assert bot.locator(".fallback-note").count() == 0
        badge = page.locator("#modeBadge").inner_text()
        assert "offline" in badge and "exact article" in badge
        assert page.locator("#sendBtn").is_enabled()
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
            page.goto(url + "/", wait_until="domcontentloaded")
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
