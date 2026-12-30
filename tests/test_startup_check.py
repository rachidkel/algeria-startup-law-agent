"""Tests for the "Check my startup" agent mode, fallback questionnaire and checklist."""

from __future__ import annotations

import contextlib
import http.client
import json
import re
import threading
from pathlib import Path

import pytest

import src.llm_client as llm_client
import src.startup_check as sc
import src.web as web
from src.agent import StartupLawAgent
from src.config import Settings
from src.obligations import ROUTING_TOPIC_LABELS, TOPIC_DUTIES
from src.office_ui import OFFICE_PAGE
from src.startup_check import (
    CheckError,
    build_checklist,
    handle_check_answer,
    new_check_state,
    start_check,
)
from src.startup_extract import (
    CHECKLIST_TOPICS,
    FACT_ORDER,
    LOOKUP_TOPICS,
    MAX_MODEL_CALLS,
    MAX_STEPS,
    OPTION_KEYS,
    ActionError,
    extract_facts,
    normalize_answer,
    parse_action,
)
from src.startup_i18n import (
    AR_LANGS,
    BETA_LABELS,
    FACT_LABELS,
    LANGS,
    OPTION_LABELS,
    QUESTIONS,
    STRINGS,
    TOPIC_NAMES,
    question_text,
    text as i18n_text,
)
from src.web import HTML_PAGE, create_server

PAYLOAD_KEYS = {
    "status",
    "language",
    "mode",
    "fallback",
    "fallback_reason",
    "steps",
    "history",
    "message",
    "question",
    "checklist",
    "refused",
    "not_legal_advice",
    "labels",
    "progress",
}
CHECK_IDS = (
    "checkToggle",
    "checkPanel",
    "checkDescription",
    "checkStartBtn",
    "checkQuestion",
    "checkQText",
    "checkOptions",
    "checkAnswerInput",
    "checkAnswerBtn",
    "checkSkipBtn",
    "checkBuildBtn",
    "checkSteps",
    "checkStepsWrap",
    "checkResult",
    "checkMessage",
    "checkChecklist",
    "checkFallback",
    "checkStatus",
    "checkRestartRow",
    "checkRestartBtn",
    "checkClose",
)

SHOP_DESC = "I want to launch an online shop selling clothes. Not registered yet."
SAAS_DESC = "I have a SaaS app using Firebase. Users create accounts and pay online. We are an EURL."
CRYPTO_DESC = "I want to launch a crypto exchange platform with a wallet and bitcoin trading."
CONSULTING_DESC = (
    "I run a consulting firm in Algiers, registered as an EURL. "
    "We do not sell online, collect no personal data and send no marketing."
)


def _offline() -> Settings:
    return Settings(provider="offline")


def _gemini() -> Settings:
    return Settings(provider="gemini", gemini_api_key="dummy-key")


def _drain(state, settings, answers=None, default="not_sure"):
    """Answer every remaining question (or skip/build when asked) and return the last payload."""
    answers = dict(answers or {})
    res = start_check(state, settings)
    guard = 0
    while res["status"] == "question" and guard < 12:
        guard += 1
        fid = res["question"]["fact_id"]
        action = answers.get(fid, default)
        if action in ("skip", "build"):
            res = handle_check_answer(state, settings, action=action)
        else:
            res = handle_check_answer(state, settings, answer=action)
    assert res["status"] != "question", "questionnaire did not terminate"
    return res


def _section_topics(checklist, section_id):
    section = next(s for s in checklist["sections"] if s["id"] == section_id)
    return [item["topic_id"] for item in section["items"]]


def _mock_model(monkeypatch, replies):
    """Patch the Gemini call with a scripted list of replies (or exceptions to raise)."""
    calls = []
    queue = list(replies)

    def fake(settings, system_prompt, messages, on_delta=None):
        calls.append({"settings": settings, "system": system_prompt, "messages": messages})
        if not queue:
            raise AssertionError("unexpected model call: scripted replies exhausted")
        reply = queue.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(llm_client, "_call_gemini_resilient", fake)
    return calls


# ---------------------------------------------------------------------------
# Core scenarios (offline questionnaire and deterministic checklist)
# ---------------------------------------------------------------------------


def test_online_shop_offline_questionnaire_and_checklist() -> None:
    state = new_check_state(SHOP_DESC)
    res = start_check(state, _offline())

    assert set(res) == PAYLOAD_KEYS
    assert res["status"] == "question"
    assert res["mode"] == "questionnaire"
    assert res["fallback"] is True
    assert res["fallback_reason"] == "no_key"
    assert res["language"] == "en"
    assert res["progress"] == {"steps_used": 1, "max_steps": MAX_STEPS}
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert res["question"]["text"] == question_text("en", "collects_personal_data")
    assert [o["key"] for o in res["question"]["options"]] == list(
        OPTION_KEYS["collects_personal_data"]
    )
    assert res["question"]["allow_free_text"] is True
    assert res["steps"] == [
        i18n_text("en", "step_reading"),
        i18n_text("en", "step_fallback"),
        i18n_text("en", "step_asking").format(
            topic=FACT_LABELS["collects_personal_data"]["en"]
        ),
    ]
    assert res["history"] == res["steps"]
    assert res["checklist"] is None
    assert res["refused"] is False
    assert res["not_legal_advice"] == BETA_LABELS["en"]
    assert res["labels"]["not_legal_advice"] == BETA_LABELS["en"]
    assert res["labels"]["what"] == "What to do"

    # Answering one fact returns the next question, never more than one at a time.
    nxt = handle_check_answer(state, _offline(), answer="contact")
    assert nxt["status"] == "question"
    assert nxt["question"]["fact_id"] == "data_hosting"
    assert nxt["steps"] == [
        i18n_text("en", "step_answered").format(
            topic=f"{FACT_LABELS['collects_personal_data']['en']}: {OPTION_LABELS['collects_personal_data']['contact']['en']}"
        ),
        i18n_text("en", "step_asking").format(topic=FACT_LABELS["data_hosting"]["en"]),
    ]

    nxt = handle_check_answer(state, _offline(), answer="abroad_cloud")
    assert nxt["question"]["fact_id"] == "sends_marketing"
    final = handle_check_answer(state, _offline(), answer="yes")

    assert final["status"] == "checklist"
    assert final["mode"] == "questionnaire"
    assert final["fallback"] is True
    assert final["fallback_reason"] == "no_key"
    checklist = final["checklist"]
    assert checklist["built_by"] == "code"
    assert checklist["counts"] == {"applies": 9, "may_apply": 3, "not_covered": 1}
    assert _section_topics(checklist, "applies") == [
        "ecommerce",
        "company_creation",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    ]
    assert _section_topics(checklist, "may_apply") == [
        "auto_entrepreneur",
        "sas",
        "startup_label",
    ]
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    assert checklist["not_legal_advice"] == BETA_LABELS["en"]
    assert checklist["disclaimer"] == i18n_text("en", "final_disclaimer")
    assert [f["fact_id"] for f in checklist["facts_summary"]] == list(FACT_ORDER)
    assert "Applies to you: 9" in final["message"]
    assert "May apply" in final["message"] and "3" in final["message"]

    ecommerce = next(
        item for item in checklist["sections"][0]["items"] if item["topic_id"] == "ecommerce"
    )
    duty = TOPIC_DUTIES["ecommerce"]
    assert ecommerce["status"] == "applies"
    assert ecommerce["title"] == TOPIC_NAMES["ecommerce"]["en"]
    assert ecommerce["what"] == duty.text("en")[0]
    assert ecommerce["risk"] == duty.text("en")[1]
    assert ecommerce["source"] == (duty.refs_text("en") or duty.law_code)
    assert ecommerce["why"]
    assert "Selling online" in ecommerce["why"]
    assert "Yes, online sales" in ecommerce["why"]
    assert ecommerce["law_code"] == duty.law_code
    assert ecommerce["articles"] == [f"{law} {art}" for law, art in duty.articles]
    assert ecommerce["portals"] == list(duty.portals)
    assert ecommerce["source_articles"]
    for art in ecommerce["source_articles"]:
        assert set(art) == {"law_code", "article", "title", "portal"}
        assert art["law_code"] and art["article"] and art["title"]

    # Every item has the required code-built fields.
    for section in checklist["sections"]:
        assert section["title"] == i18n_text("en", f"section_{section['id']}")
        for item in section["items"]:
            for key in (
                "topic_id",
                "title",
                "status",
                "what",
                "why",
                "risk",
                "source",
                "law_code",
            ):
                assert item[key] not in (None, ""), (key, item["topic_id"])
            for key in ("articles", "source_articles", "portals"):
                assert isinstance(item[key], list), (key, item["topic_id"])
            assert item["status"] == section["id"]
    # Final history keeps the cumulative plain-language steps.
    assert final["history"][:3] == res["steps"]
    assert final["steps"][-1] == i18n_text("en", "step_building")


def test_saas_firebase_extracts_facts_and_skips_irrelevant_questions() -> None:
    state = new_check_state(SAAS_DESC)
    res = start_check(state, _offline())
    assert state["facts"] == {
        "business_activity": "saas",
        "sells_online": "yes",
        "collects_personal_data": "mixed",
        "data_hosting": "abroad_cloud",
        "sends_marketing": None,
        "company_form": "eurl_sarl",
    }
    # All facts were extracted except marketing, so only that question is asked.
    assert res["status"] == "question"
    assert res["question"]["fact_id"] == "sends_marketing"
    final = handle_check_answer(state, _offline(), answer="no")
    assert final["status"] == "checklist"
    checklist = final["checklist"]
    assert checklist["counts"] == {"applies": 7, "may_apply": 1, "not_covered": 5}
    assert _section_topics(checklist, "applies") == [
        "ecommerce",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
    ]
    assert _section_topics(checklist, "may_apply") == ["startup_label"]
    assert _section_topics(checklist, "not_covered") == [
        "crypto",
        "company_creation",
        "auto_entrepreneur",
        "sas",
        "data_marketing",
    ]
    summary = {f["fact_id"]: f["value"] for f in checklist["facts_summary"]}
    assert summary == state["facts"]
    assert summary["sends_marketing"] == "no"


def test_crypto_idea_builds_single_crypto_item_without_questions() -> None:
    state = new_check_state(CRYPTO_DESC)
    res = start_check(state, _offline())
    assert res["status"] == "checklist"
    assert res["progress"]["steps_used"] == 0
    assert res["question"] is None
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 1, "may_apply": 0, "not_covered": 12}
    assert _section_topics(checklist, "applies") == ["crypto"]
    assert _section_topics(checklist, "may_apply") == []
    assert len(_section_topics(checklist, "not_covered")) == 12
    crypto = checklist["sections"][0]["items"][0]
    assert "25-10" in crypto["source"]
    assert len(crypto["source_articles"]) >= 2
    assert any(art["law_code"] == "25-10" for art in crypto["source_articles"])
    assert crypto["what"] == TOPIC_DUTIES["crypto"].text("en")[0]
    assert crypto["risk"] == TOPIC_DUTIES["crypto"].text("en")[1]
    priority = i18n_text("en", "why_crypto_priority")
    assert "25-10" in priority
    for item in checklist["sections"][2]["items"]:
        assert item["topic_id"] != "crypto"
        assert item["why"] == priority
        assert item["what"] == i18n_text("en", "not_covered_what")
        assert item["risk"] == i18n_text("en", "not_covered_risk")
        assert item["source"]  # still cites the curated source for transparency


def test_incomplete_description_skips_stay_unknown_and_may_apply() -> None:
    state = new_check_state("I have a business idea.")
    res = start_check(state, _offline())
    assert res["status"] == "question"
    assert res["question"]["fact_id"] == "sells_online"
    guard = 0
    while res["status"] == "question" and guard < 10:
        guard += 1
        res = handle_check_answer(state, _offline(), action="skip")
    assert res["status"] == "checklist"
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 0, "may_apply": 12, "not_covered": 1}
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    assert state["facts"]["sells_online"] is None
    assert state["facts"]["collects_personal_data"] is None
    assert state["facts"]["company_form"] is None
    assert set(state["skipped"]) == {
        "sells_online",
        "collects_personal_data",
        "data_hosting",
        "sends_marketing",
        "company_form",
    }
    missing_label = i18n_text("en", "not_answered")
    unanswered_why = i18n_text("en", "why_maybe")
    missing_reason = "A missing answer is never treated as “no”"
    summary = {f["fact_id"]: f for f in checklist["facts_summary"]}
    for fid in ("sells_online", "collects_personal_data", "data_hosting", "sends_marketing", "company_form"):
        assert summary[fid]["value"] is None
        assert summary[fid]["answer"] == missing_label
    may_items = checklist["sections"][1]["items"]
    assert "ecommerce" in [i["topic_id"] for i in may_items]
    for item in may_items:
        assert item["status"] == "may_apply"
        # A skipped answer is described as missing/unclear, never as a "no" answer.
        if item["topic_id"] not in ("auto_entrepreneur", "sas", "startup_label"):
            assert item["why"].startswith(unanswered_why.split("{")[0])
            assert missing_reason in item["why"]
    assert any(i["topic_id"] == "ecommerce" for i in may_items)
    # The skip steps were shown in plain words.
    assert i18n_text("en", "step_skipped") in res["history"]
    assert i18n_text("en", "step_building") in res["history"]


def test_not_sure_answers_stay_may_apply_never_no() -> None:
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _offline())
    answered = []
    guard = 0
    while res["status"] == "question" and guard < 10:
        guard += 1
        fid = res["question"]["fact_id"]
        # The answer key is accepted as free text exactly like a button click.
        res = handle_check_answer(state, _offline(), answer="not_sure")
        answered.append(fid)
        assert state["facts"][fid] == "not_sure"
    assert res["status"] == "checklist"
    assert answered == [
        "collects_personal_data",
        "data_hosting",
        "sends_marketing",
        "company_form",
    ]
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 1, "may_apply": 11, "not_covered": 1}
    assert _section_topics(checklist, "applies") == ["ecommerce"]
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    may = set(_section_topics(checklist, "may_apply"))
    assert {
        "company_creation",
        "auto_entrepreneur",
        "sas",
        "startup_label",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    } == may
    summary = {f["fact_id"]: f for f in checklist["facts_summary"]}
    assert summary["collects_personal_data"]["value"] == "not_sure"
    assert summary["data_hosting"]["value"] == "not_sure"
    assert summary["sends_marketing"]["value"] == "not_sure"
    assert summary["company_form"]["value"] == "not_sure"
    # "Not sure" on personal data must not read like the explicit "None" answer.
    assert summary["collects_personal_data"]["answer"] != OPTION_LABELS["collects_personal_data"]["none"]["en"]
    for item in checklist["sections"][1]["items"]:
        assert item["status"] == "may_apply"
        assert item["why"]


def test_consulting_firm_existing_eurl_no_data_builds_without_questions() -> None:
    state = new_check_state(CONSULTING_DESC)
    res = start_check(state, _offline())
    extracted = extract_facts(CONSULTING_DESC)["facts"]
    assert extracted["sells_online"] == "no"
    assert extracted["collects_personal_data"] == "none"
    assert extracted["data_hosting"] is None
    assert extracted["sends_marketing"] == "no"
    assert extracted["company_form"] == "eurl_sarl"
    assert res["status"] == "checklist"
    assert res["question"] is None
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 0, "may_apply": 1, "not_covered": 12}
    assert _section_topics(checklist, "applies") == []
    assert _section_topics(checklist, "may_apply") == ["startup_label"]
    not_covered = set(_section_topics(checklist, "not_covered"))
    assert {
        "crypto",
        "ecommerce",
        "company_creation",
        "auto_entrepreneur",
        "sas",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    } == not_covered
    # The startup label is only a possible choice for an existing EURL, not an automatic duty.
    label_item = checklist["sections"][1]["items"][0]
    assert label_item["why"] == i18n_text("en", "why_maybe_choice").format(
        fact=FACT_LABELS["company_form"]["en"],
        answer=OPTION_LABELS["company_form"]["eurl_sarl"]["en"],
    )


# ---------------------------------------------------------------------------
# Deterministic extraction / parsing / localization
# ---------------------------------------------------------------------------


def test_extract_facts_and_normalize_answers() -> None:
    shop = extract_facts(SHOP_DESC)
    assert shop == {
        "facts": {
            "business_activity": "ecommerce",
            "sells_online": "yes",
            "collects_personal_data": None,
            "data_hosting": None,
            "sends_marketing": None,
            "company_form": "not_created",
        },
        "label_intent": False,
    }
    saas = extract_facts(SAAS_DESC)
    assert saas["facts"] == {
        "business_activity": "saas",
        "sells_online": "yes",
        "collects_personal_data": "mixed",
        "data_hosting": "abroad_cloud",
        "sends_marketing": None,
        "company_form": "eurl_sarl",
    }
    crypto = extract_facts(CRYPTO_DESC)
    assert crypto["facts"]["business_activity"] == "crypto"
    assert crypto["label_intent"] is True
    for fid in ("sells_online", "collects_personal_data", "data_hosting", "sends_marketing", "company_form"):
        assert crypto["facts"][fid] is None
    unknown = extract_facts("I have an idea.")
    assert unknown == {"facts": {fid: None for fid in FACT_ORDER}, "label_intent": False}
    arabic = extract_facts("أريد إطلاق متجر إلكتروني لبيع الملابس عبر الإنترنت")
    assert arabic["facts"]["business_activity"] == "ecommerce"
    assert arabic["facts"]["sells_online"] == "yes"
    assert arabic["facts"]["company_form"] == "not_created"

    # Button keys pass through, free text is normalized, "yes" without a kind is not "no".
    assert normalize_answer("collects_personal_data", "contact") == "contact"
    assert normalize_answer("collects_personal_data", "customer phone numbers") == "contact"
    assert normalize_answer("collects_personal_data", "online payments") == "payment"
    assert normalize_answer("collects_personal_data", "user accounts") == "account"
    assert normalize_answer("collects_personal_data", "health data") == "sensitive"
    assert normalize_answer("collects_personal_data", "none") == "none"
    assert normalize_answer("collects_personal_data", "yes") == "not_sure"
    assert normalize_answer("collects_personal_data", "هواتف الزبائن") == "contact"
    assert normalize_answer("data_hosting", "AWS") == "abroad_cloud"
    assert normalize_answer("data_hosting", "our own server") == "algeria_self"
    assert normalize_answer("data_hosting", "in Algeria with a local provider") == "algeria_provider"
    assert normalize_answer("sells_online", "نعم") == "yes"
    assert normalize_answer("sells_online", "no") == "no"
    assert normalize_answer("sells_online", "maybe") == "not_sure"
    assert normalize_answer("sends_marketing", "we send SMS marketing") == "yes"
    assert normalize_answer("sends_marketing", "لا") == "no"
    assert normalize_answer("company_form", "not registered") == "not_created"
    assert normalize_answer("company_form", "SAS") == "sas"
    assert normalize_answer("company_form", "EURL") == "eurl_sarl"
    assert normalize_answer("company_form", "ما زال ما تسجلتش") == "not_created"
    assert normalize_answer("business_activity", "a SaaS platform") == "saas"
    assert normalize_answer("business_activity", "something odd") == "other"
    assert normalize_answer("nope", "yes") is None
    assert normalize_answer("sells_online", "   ") is None


def test_parse_action_accepts_only_fixed_shapes_and_strips_extra_text() -> None:
    assert parse_action('{"action":"ask_question","fact_id":"company_form"}') == {
        "action": "ask_question",
        "fact_id": "company_form",
    }
    assert parse_action(
        '{"action":"ask_question","fact_id":"company_form","what":"MODEL_MARKER"}'
    ) == {"action": "ask_question", "fact_id": "company_form"}
    assert parse_action('{"action":"lookup_topic","topic_id":"data_transfer"}') == {
        "action": "lookup_topic",
        "topic_id": "data_transfer",
    }
    assert parse_action('{"action":"lookup_topic","topic_id":"data_transfer","note":"X"}') == {
        "action": "lookup_topic",
        "topic_id": "data_transfer",
    }
    assert parse_action('{"action":"build_checklist"}') == {"action": "build_checklist"}
    assert parse_action('{"action":"build_checklist","what":"MODEL_DUTY"}') == {
        "action": "build_checklist"
    }
    framed = parse_action('```json\n{"action":"build_checklist"}\n```')
    assert framed == {"action": "build_checklist"}
    scope = parse_action('{"action":"out_of_scope","reason":"  outside Algeria  "}')
    assert scope == {"action": "out_of_scope", "reason": "outside Algeria"}
    long_scope = parse_action(
        json.dumps({"action": "out_of_scope", "reason": "x" * 500})
    )
    assert long_scope == {"action": "out_of_scope", "reason": "x" * 300}
    assert parse_action('{"action":"out_of_scope","reason":123}') == {
        "action": "out_of_scope",
        "reason": "",
    }
    assert parse_action('{"action":"out_of_scope"}') == {
        "action": "out_of_scope",
        "reason": "",
    }

    invalid_replies = (
        "",
        "   ",
        None,
        123,
        "not json",
        "[]",
        '["build_checklist"]',
        "{}",
        '{"action":5}',
        '{"action":"delete_everything"}',
        '{"action":"ask_question"}',
        '{"action":"ask_question","fact_id":"nope"}',
        '{"action":"ask_question","fact_id":5}',
        '{"action":"lookup_topic"}',
        '{"action":"lookup_topic","topic_id":"unknown"}',
        '{"action":"lookup_topic","topic_id":"not_a_topic"}',
        '{"action":"lookup_topic","topic_id":7}',
    )
    for raw in invalid_replies:
        with pytest.raises(ActionError):
            parse_action(raw)


def test_i18n_is_complete_and_fixed_lists_stay_consistent() -> None:
    assert LANGS == ("en", "fr", "ar", "ary-dz")
    assert AR_LANGS == ("ar", "ary-dz")
    assert MAX_STEPS == 8
    assert MAX_MODEL_CALLS == 12
    assert set(BETA_LABELS) == set(LANGS)
    for lang in LANGS:
        assert BETA_LABELS[lang]
        for key, table in STRINGS.items():
            assert set(table) == set(LANGS), (key, table)
            assert table[lang] and table[lang].strip(), (key, lang)
    assert set(FACT_LABELS) == set(FACT_ORDER)
    assert set(QUESTIONS) == set(FACT_ORDER)
    assert set(OPTION_LABELS) == set(OPTION_KEYS)
    for fid in FACT_ORDER:
        for lang in LANGS:
            assert FACT_LABELS[fid][lang] and QUESTIONS[fid][lang]
        assert set(OPTION_LABELS[fid]) == set(OPTION_KEYS[fid])
        for key in OPTION_KEYS[fid]:
            assert set(OPTION_LABELS[fid][key]) == set(LANGS)
            for lang in LANGS:
                assert OPTION_LABELS[fid][key][lang]
    assert set(TOPIC_NAMES) == set(CHECKLIST_TOPICS)
    for topic in CHECKLIST_TOPICS:
        assert set(TOPIC_NAMES[topic]) == set(LANGS)
        for lang in LANGS:
            assert TOPIC_NAMES[topic][lang]
        assert topic in TOPIC_DUTIES
    # Every lookup id is a real workflow routing label, and every checklist topic is
    # included in the lookup vocabulary the model may use.
    assert set(LOOKUP_TOPICS) <= set(ROUTING_TOPIC_LABELS)
    assert set(CHECKLIST_TOPICS) <= set(LOOKUP_TOPICS)
    assert len(LOOKUP_TOPICS) == len(set(LOOKUP_TOPICS)) == 27
    assert len(CHECKLIST_TOPICS) == len(set(CHECKLIST_TOPICS)) == 13


def test_checklist_fields_are_localized_and_source_curated_in_four_languages() -> None:
    facts = {
        "business_activity": "ecommerce",
        "sells_online": "yes",
        "collects_personal_data": "contact",
        "data_hosting": "abroad_cloud",
        "sends_marketing": "yes",
        "company_form": "not_created",
    }
    built = {}
    for lang in LANGS:
        state = new_check_state("", language=lang)
        state["facts"] = dict(facts)
        checklist = build_checklist(state)
        built[lang] = checklist
        assert checklist["language"] == lang
        assert checklist["built_by"] == "code"
        assert checklist["not_legal_advice"] == BETA_LABELS[lang]
        assert checklist["disclaimer"] == i18n_text(lang, "final_disclaimer")
        assert checklist["counts"] == {"applies": 9, "may_apply": 3, "not_covered": 1}
        assert sum(checklist["counts"].values()) == len(CHECKLIST_TOPICS)
        assert [s["id"] for s in checklist["sections"]] == [
            "applies",
            "may_apply",
            "not_covered",
        ]
        for section in checklist["sections"]:
            assert section["title"] == i18n_text(lang, f"section_{section['id']}")
            for item in section["items"]:
                topic = item["topic_id"]
                duty = TOPIC_DUTIES[topic]
                assert item["title"] == TOPIC_NAMES[topic][lang]
                assert item["what"] and item["why"] and item["risk"] and item["source"]
                assert item["status"] == section["id"]
                assert item["source"] == (duty.refs_text(lang) or duty.law_code)
                assert item["law_code"] == duty.law_code
                assert item["articles"] == [f"{law} {art}" for law, art in duty.articles]
                assert item["portals"] == list(duty.portals)
                expected_articles = {(law, art) for law, art in duty.articles}
                for art in item["source_articles"]:
                    assert (art["law_code"], art["article"]) in expected_articles
                    assert art["title"]
                if section["id"] == "not_covered":
                    assert item["what"] == i18n_text(lang, "not_covered_what")
                    assert item["risk"] == i18n_text(lang, "not_covered_risk")
                else:
                    expected_what, expected_risk = duty.text(lang)
                    assert item["what"] == expected_what
                    assert item["risk"] == expected_risk
        summary = checklist["facts_summary"]
        assert len(summary) == len(FACT_ORDER)
        for row in summary:
            assert set(row) == {"fact_id", "label", "value", "answer"}
            assert row["label"] == FACT_LABELS[row["fact_id"]][lang]
            assert row["answer"] and row["value"] == facts[row["fact_id"]]

    # Localization really changes: EN/FR differ, and Arabic scripts use RTL languages.
    assert built["en"]["sections"][0]["title"] == "Applies to you"
    assert built["fr"]["sections"][0]["title"] == "S’applique à vous"
    assert built["ar"]["sections"][0]["title"] == "تنطبق عليك"
    assert built["ary-dz"]["sections"][0]["title"] == "تنطبق عليك"
    assert built["ar"]["sections"][0]["items"][0]["what"] != built["en"]["sections"][0]["items"][0]["what"]
    assert built["ary-dz"]["sections"][2]["title"] == "ماشي مشمولة"
    for lang in AR_LANGS:
        assert re.search(r"[\u0600-\u06FF]", built[lang]["disclaimer"])
        assert re.search(r"[\u0600-\u06FF]", built[lang]["sections"][0]["items"][0]["what"])


# ---------------------------------------------------------------------------
# Gemini action loop (mocked), limits, fallback reasons and refusals
# ---------------------------------------------------------------------------


def test_missing_key_or_non_gemini_provider_uses_questionnaire(monkeypatch) -> None:
    calls = _mock_model(monkeypatch, [])
    for settings in (
        Settings(provider="offline"),
        Settings(provider="gemini", gemini_api_key=""),
        Settings(provider="openai", openai_api_key="dummy-key"),
    ):
        state = new_check_state("I sell clothes online.")
        res = start_check(state, settings)
        assert res["status"] == "question"
        assert res["mode"] == "questionnaire"
        assert res["fallback"] is True
        assert res["fallback_reason"] == "no_key"
        assert state["model_calls"] == 0
        assert res["question"]["fact_id"] == "collects_personal_data"
    assert calls == []


def test_agent_loop_asks_question_then_builds_from_mocked_gemini(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        [
            '{"action":"lookup_topic","topic_id":"ecommerce"}',
            '{"action":"ask_question","fact_id":"collects_personal_data"}',
            '{"action":"build_checklist"}',
        ],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert res["mode"] == "agent"
    assert res["fallback"] is False
    assert res["fallback_reason"] == ""
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert res["progress"] == {"steps_used": 2, "max_steps": MAX_STEPS}
    assert res["steps"] == [
        i18n_text("en", "step_reading"),
        i18n_text("en", "step_lookup").format(topic=TOPIC_NAMES["ecommerce"]["en"]),
        i18n_text("en", "step_asking").format(
            topic=FACT_LABELS["collects_personal_data"]["en"]
        ),
    ]
    assert len(calls) == 2
    system = calls[0]["system"]
    for needle in (
        "NEVER write legal advice",
        "Reply with ONLY one strict JSON object",
        "Never ask for a name, email, phone number or other contact details",
        "Unanswered facts stay unknown",
        "Crypto/virtual-asset ideas ARE in scope",
        "ask_question",
        "lookup_topic",
        "build_checklist",
        "out_of_scope",
    ):
        assert needle in system, needle
    # The first user message carries the description and code-extracted facts.
    initial = calls[0]["messages"][0]["content"]
    assert "I sell clothes online." in initial
    assert '"business_activity": "ecommerce"' in initial
    assert '"sells_online": "yes"' in initial
    # The lookup observation returned to the model is structured and code-validated.
    observation = calls[1]["messages"][-1]["content"]
    assert "Observation:" in observation
    assert '"action": "lookup_topic"' in observation
    assert '"preliminary_section": "applies"' in observation

    final = handle_check_answer(
        state, _gemini(), answer="contact", fact_id="collects_personal_data"
    )
    assert final["status"] == "checklist"
    assert final["mode"] == "agent"
    assert final["fallback"] is False
    assert final["progress"]["steps_used"] == 3
    assert len(calls) == 3
    assert state["model_calls"] == 3
    assert final["steps"][0] == i18n_text("en", "step_answered").format(
        topic=f"{FACT_LABELS['collects_personal_data']['en']}: {OPTION_LABELS['collects_personal_data']['contact']['en']}"
    )
    assert final["checklist"]["counts"] == {"applies": 5, "may_apply": 7, "not_covered": 1}
    assert _section_topics(final["checklist"], "applies") == [
        "ecommerce",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
    ]
    # Final answer observation included the structured answer, not a free-form model duty.
    assert "collects_personal_data with value contact" in calls[-1]["messages"][-1]["content"]


def _run_scripted_check(monkeypatch, description, script, answer_plan):
    calls = _mock_model(monkeypatch, script)
    state = new_check_state(description)
    res = start_check(state, _gemini())
    guard = 0
    while res["status"] == "question" and guard < 10:
        guard += 1
        fid = res["question"]["fact_id"]
        action = answer_plan[fid]
        if action in ("skip", "build"):
            res = handle_check_answer(state, _gemini(), action=action)
        else:
            res = handle_check_answer(state, _gemini(), answer=action)
    return state, res, calls


def test_mocked_gemini_scenarios_online_shop_saas_crypto_and_incomplete(monkeypatch) -> None:
    # Online shop: the model asks the three missing facts one at a time, then builds.
    state, res, calls = _run_scripted_check(
        monkeypatch,
        SHOP_DESC,
        [
            '{"action":"ask_question","fact_id":"collects_personal_data"}',
            '{"action":"ask_question","fact_id":"data_hosting"}',
            '{"action":"ask_question","fact_id":"sends_marketing"}',
            '{"action":"build_checklist"}',
        ],
        {
            "collects_personal_data": "contact",
            "data_hosting": "abroad_cloud",
            "sends_marketing": "yes",
        },
    )
    assert res["status"] == "checklist"
    assert res["mode"] == "agent" and res["fallback"] is False
    assert len(calls) == 4
    assert state["steps_used"] == 4
    assert res["checklist"]["counts"] == {"applies": 9, "may_apply": 3, "not_covered": 1}
    assert _section_topics(res["checklist"], "applies") == [
        "ecommerce",
        "company_creation",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    ]
    assert _section_topics(res["checklist"], "not_covered") == ["crypto"]

    # SaaS using Firebase: only marketing is missing; answering "no" excludes marketing.
    state, res, calls = _run_scripted_check(
        monkeypatch,
        SAAS_DESC,
        [
            '{"action":"ask_question","fact_id":"sends_marketing"}',
            '{"action":"build_checklist"}',
        ],
        {"sends_marketing": "no"},
    )
    assert res["status"] == "checklist"
    assert res["mode"] == "agent" and res["fallback"] is False
    assert len(calls) == 2
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 7, "may_apply": 1, "not_covered": 5}
    assert "data_transfer" in _section_topics(checklist, "applies")
    assert "data_marketing" not in _section_topics(checklist, "applies")
    assert _section_topics(checklist, "not_covered") == [
        "crypto",
        "company_creation",
        "auto_entrepreneur",
        "sas",
        "data_marketing",
    ]
    assert _section_topics(checklist, "may_apply") == ["startup_label"]

    # Crypto idea: in scope, the model builds immediately and code applies only the ban.
    state, res, calls = _run_scripted_check(
        monkeypatch,
        CRYPTO_DESC,
        ['{"action":"build_checklist"}'],
        {},
    )
    assert res["status"] == "checklist"
    assert res["mode"] == "agent" and res["fallback"] is False
    assert len(calls) == 1
    assert res["checklist"]["counts"] == {"applies": 1, "may_apply": 0, "not_covered": 12}
    assert _section_topics(res["checklist"], "applies") == ["crypto"]
    assert len(_section_topics(res["checklist"], "not_covered")) == 12

    # Incomplete description: the model asks the missing fact; skipping it stays unknown.
    state, res, calls = _run_scripted_check(
        monkeypatch,
        "I have a business idea.",
        [
            '{"action":"ask_question","fact_id":"sells_online"}',
            '{"action":"build_checklist"}',
        ],
        {"sells_online": "skip"},
    )
    assert res["status"] == "checklist"
    assert res["mode"] == "agent" and res["fallback"] is False
    assert len(calls) == 2
    assert state["skipped"] == ["sells_online"]
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 0, "may_apply": 12, "not_covered": 1}
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    assert "ecommerce" in _section_topics(checklist, "may_apply")
    ecommerce = next(
        item for item in checklist["sections"][1]["items"] if item["topic_id"] == "ecommerce"
    )
    assert "A missing answer is never treated as “no”" in ecommerce["why"]
    assert ecommerce["status"] == "may_apply"


def test_agent_invalid_reply_is_retried_once_with_correction_then_continues(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        [
            "NOT JSON AT ALL",
            '{"action":"build_checklist"}',
        ],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "checklist"
    assert res["mode"] == "agent"
    assert res["fallback"] is False
    assert res["fallback_reason"] == ""
    assert len(calls) == 2
    assert state["invalid_replies"] == 1
    assert state["model_calls"] == 2
    assert res["progress"]["steps_used"] == 1
    assert res["steps"][-2:] == [
        i18n_text("en", "step_reading"),
        i18n_text("en", "step_building"),
    ]
    # The retry includes a corrective observation and counts as a call, not a user step.
    retry_messages = calls[1]["messages"]
    assert retry_messages[-2]["role"] == "assistant"
    assert retry_messages[-2]["content"] == "NOT JSON AT ALL"
    assert retry_messages[-1]["role"] == "user"
    assert "invalid reply" in retry_messages[-1]["content"].lower()
    assert "strict JSON action" in retry_messages[-1]["content"]


def test_agent_invalid_reply_twice_falls_back_to_questionnaire(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        [
            "not json",
            '{"action":"hack_the_law"}',
        ],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert res["mode"] == "questionnaire"
    assert res["fallback"] is True
    assert res["fallback_reason"] == "invalid_reply"
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert len(calls) == 2
    assert state["model_calls"] == 2
    assert state["invalid_replies"] == 2
    assert i18n_text("en", "step_invalid") in res["steps"]
    # The fixed questionnaire keeps working and makes no further model calls.
    nxt = handle_check_answer(state, _gemini(), answer="contact")
    assert nxt["status"] == "question"
    assert nxt["question"]["fact_id"] == "data_hosting"
    assert nxt["mode"] == "questionnaire"
    assert nxt["fallback"] is True
    assert len(calls) == 2


def test_agent_exception_falls_back_with_model_error(monkeypatch) -> None:
    calls = _mock_model(monkeypatch, [])
    queue_error = {"error": RuntimeError("503 UNAVAILABLE secret upstream detail")}

    def boom(settings, system_prompt, messages, on_delta=None):
        calls.append(messages)
        raise queue_error["error"]

    monkeypatch.setattr(llm_client, "_call_gemini_resilient", boom)
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert res["mode"] == "questionnaire"
    assert res["fallback"] is True
    assert res["fallback_reason"] == "model_error"
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert len(calls) == 1
    assert state["model_calls"] == 1
    assert i18n_text("en", "step_error") in res["steps"]
    assert "secret upstream detail" not in json.dumps(res, ensure_ascii=False)
    # No further model calls after fallback.
    handle_check_answer(state, _gemini(), answer="contact")
    assert len(calls) == 1


def test_agent_call_limit_falls_back_to_questionnaire(monkeypatch) -> None:
    monkeypatch.setattr(sc, "MAX_MODEL_CALLS", 3)
    calls = _mock_model(
        monkeypatch,
        ['{"action":"lookup_topic","topic_id":"ecommerce"}'] * 3,
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert res["mode"] == "questionnaire"
    assert res["fallback"] is True
    assert res["fallback_reason"] == "call_limit"
    assert len(calls) == 3
    assert state["model_calls"] == 3
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert i18n_text("en", "step_call_limit") in res["steps"]
    assert res["progress"]["steps_used"] == 4
    nxt = handle_check_answer(state, _gemini(), answer="contact")
    assert nxt["question"]["fact_id"] == "data_hosting"
    assert len(calls) == 3


def test_agent_step_limit_auto_builds_checklist(monkeypatch) -> None:
    replies = ['{"action":"lookup_topic","topic_id":"ecommerce"}'] * MAX_STEPS
    calls = _mock_model(monkeypatch, replies)
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "checklist"
    assert res["mode"] == "agent"
    assert res["fallback"] is False
    assert res["fallback_reason"] == ""
    assert res["progress"] == {"steps_used": MAX_STEPS, "max_steps": MAX_STEPS}
    assert len(calls) == MAX_STEPS
    assert state["steps_used"] == MAX_STEPS
    assert i18n_text("en", "step_limit") in res["steps"]
    assert res["steps"][-1] == i18n_text("en", "step_building")
    assert res["question"] is None
    checklist = res["checklist"]
    assert checklist["built_by"] == "code"
    assert checklist["counts"] == {"applies": 1, "may_apply": 11, "not_covered": 1}
    assert _section_topics(checklist, "applies") == ["ecommerce"]


def test_agent_out_of_scope_stops_without_checklist(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        ['{"action":"out_of_scope","reason":"restaurant in Paris, not Algeria"}'],
    )
    state = new_check_state("I want to open a restaurant in Paris.")
    res = start_check(state, _gemini())
    assert res["status"] == "out_of_scope"
    assert res["mode"] == "agent"
    assert res["fallback"] is False
    assert res["checklist"] is None
    assert res["question"] is None
    assert res["refused"] is False
    assert res["message"] == i18n_text("en", "out_of_scope")
    assert res["steps"] == [
        i18n_text("en", "step_reading"),
        i18n_text("en", "step_out_of_scope"),
    ]
    assert res["progress"]["steps_used"] == 1
    assert len(calls) == 1
    assert "restaurant in Paris" not in json.dumps(res, ensure_ascii=False)
    with pytest.raises(CheckError):
        handle_check_answer(state, _gemini(), answer="yes")


def test_agent_skip_and_repeated_question_are_plain_steps(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        [
            '{"action":"ask_question","fact_id":"collects_personal_data"}',
            '{"action":"ask_question","fact_id":"collects_personal_data"}',
            '{"action":"build_checklist"}',
        ],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert res["question"]["fact_id"] == "collects_personal_data"
    skipped = handle_check_answer(state, _gemini(), action="skip")
    assert skipped["status"] == "checklist"
    assert len(calls) == 3
    assert state["skipped"] == ["collects_personal_data"]
    assert skipped["steps"][0] == i18n_text("en", "step_skipped")
    assert skipped["steps"][1] == i18n_text("en", "step_already_known")
    assert skipped["steps"][2] == i18n_text("en", "step_building")
    assert skipped["progress"]["steps_used"] == 3
    checklist = skipped["checklist"]
    assert checklist["counts"] == {"applies": 1, "may_apply": 11, "not_covered": 1}
    data_items = [
        item
        for section in checklist["sections"][1:]
        for item in section["items"]
        if item["topic_id"] in ("data_consent", "data_declare", "data_protect", "data_dpo")
    ]
    assert len(data_items) == 4
    for item in data_items:
        assert item["status"] == "may_apply"
        assert "A missing answer is never treated as “no”" in item["why"]
    skipped_summary = next(
        f for f in checklist["facts_summary"] if f["fact_id"] == "collects_personal_data"
    )
    assert skipped_summary["value"] is None
    assert skipped_summary["answer"] == i18n_text("en", "not_answered")


def test_agent_build_now_finishes_without_new_model_call(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        ['{"action":"ask_question","fact_id":"collects_personal_data"}'],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "question"
    assert len(calls) == 1
    final = handle_check_answer(state, _gemini(), action="build")
    assert final["status"] == "checklist"
    assert final["mode"] == "agent"
    assert len(calls) == 1
    assert state["pending_fact"] is None
    assert final["steps"][0] == i18n_text("en", "step_build_now")
    assert final["steps"][-1] == i18n_text("en", "step_building")
    assert final["checklist"]["built_by"] == "code"
    assert final["checklist"]["counts"] == {"applies": 1, "may_apply": 11, "not_covered": 1}
    with pytest.raises(CheckError):
        handle_check_answer(state, _gemini(), answer="contact")


def test_evasion_is_refused_in_description_and_in_answer(monkeypatch) -> None:
    # Refusal on start: no model call at all, no checklist, plain-language step.
    calls = _mock_model(monkeypatch, [])
    state = new_check_state("How do I avoid declaring my customer database to ANPDP?")
    res = start_check(state, _gemini())
    assert res["status"] == "refused"
    assert res["refused"] is True
    assert res["checklist"] is None
    assert res["question"] is None
    assert res["steps"] == [i18n_text("en", "step_refused")]
    assert res["message"]
    assert calls == []
    assert state["model_calls"] == 0
    with pytest.raises(CheckError):
        handle_check_answer(state, _gemini(), answer="yes")

    # Refusal on an answer: stops the loop immediately, without asking Gemini again.
    calls = _mock_model(
        monkeypatch,
        ['{"action":"ask_question","fact_id":"collects_personal_data"}'],
    )
    state = new_check_state("I sell clothes online.")
    start = start_check(state, _gemini())
    assert start["status"] == "question"
    assert len(calls) == 1
    refused = handle_check_answer(
        state,
        _gemini(),
        answer="I want to hide my customer data from the ANPDP and avoid fines.",
    )
    assert refused["status"] == "refused"
    assert refused["refused"] is True
    assert refused["checklist"] is None
    assert refused["mode"] == "agent"
    assert refused["fallback"] is False
    assert refused["steps"] == [i18n_text("en", "step_refused")]
    assert len(calls) == 1
    assert state["model_calls"] == 1
    with pytest.raises(CheckError):
        handle_check_answer(state, _gemini(), answer="contact")

    # The refusal filter is localized in the same four languages.
    for lang in LANGS:
        state = new_check_state("How do I avoid declaring my customer database to ANPDP?", language=lang)
        res = start_check(state, _offline())
        assert res["status"] == "refused"
        assert res["refused"] is True
        assert res["language"] == lang
        assert res["message"]


def test_checklist_never_uses_model_text_and_ignores_extra_json_keys(monkeypatch) -> None:
    marker = "MODEL_DUTY_MARKER_42"
    calls = _mock_model(
        monkeypatch,
        [
            json.dumps(
                {
                    "action": "lookup_topic",
                    "topic_id": "ecommerce",
                    "reason": marker,
                    "what": marker,
                }
            ),
            json.dumps(
                {
                    "action": "build_checklist",
                    "what": marker,
                    "risk": marker,
                    "source": marker,
                    "article": marker,
                    "deadline": marker,
                }
            ),
        ],
    )
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _gemini())
    assert res["status"] == "checklist"
    assert len(calls) == 2
    serialized = json.dumps(res, ensure_ascii=False)
    assert marker not in serialized
    checklist = res["checklist"]
    assert checklist["built_by"] == "code"
    for section in checklist["sections"]:
        for item in section["items"]:
            topic = item["topic_id"]
            duty = TOPIC_DUTIES[topic]
            assert item["title"] == TOPIC_NAMES[topic]["en"]
            assert item["why"]
            assert item["source"] == (duty.refs_text("en") or duty.law_code)
            if section["id"] == "not_covered":
                assert item["what"] == i18n_text("en", "not_covered_what")
                assert item["risk"] == i18n_text("en", "not_covered_risk")
            else:
                assert item["what"] == duty.text("en")[0]
                assert item["risk"] == duty.text("en")[1]
            assert marker not in json.dumps(item, ensure_ascii=False)


# ---------------------------------------------------------------------------
# HTTP endpoints, privacy, shared limits and error handling
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def _serve(feedback_path: Path | None = None, **overrides):
    overrides.setdefault("provider", "offline")
    if overrides.get("provider") == "gemini":
        overrides.setdefault("gemini_api_key", "dummy-key")
    settings = Settings(web_port=0, **overrides)
    agent = StartupLawAgent(settings)
    kwargs = {"settings": settings}
    if feedback_path is not None:
        kwargs["feedback_path"] = feedback_path
    server = create_server(agent=agent, **kwargs)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(port: int, method: str, path: str, payload=None, cookie: str | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    headers: dict[str, str] = {}
    body = None
    if payload is not None:
        body = json.dumps(payload)
        headers["Content-Type"] = "application/json"
    if cookie:
        headers["Cookie"] = cookie
    conn.request(method, path, body=body, headers=headers)
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8")
    resp_headers = {k.lower(): v for k, v in resp.getheaders()}
    set_cookie = resp_headers.get("set-cookie", "")
    new_cookie = set_cookie.split(";", 1)[0] if set_cookie else None
    conn.close()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = None
    return resp.status, data, (new_cookie or cookie), resp_headers, raw


def _post(port: int, path: str, payload, cookie: str | None = None):
    return _request(port, "POST", path, payload, cookie)


def test_http_check_full_flow_validation_localization_and_reset() -> None:
    with _serve() as port:
        # Pages still load.
        for path in ("/", "/office", "/chat"):
            status, _, _, _, raw = _request(port, "GET", path)
            assert status == 200
            assert "Check my startup" in raw

        # No active check yet -> 409 conflict, with a session cookie.
        status, data, cookie, _, _ = _post(port, "/api/check/answer", {"action": "answer", "answer": "yes"})
        assert status == 409
        assert "No check is active" in data["error"]
        assert cookie and cookie.startswith("lexdz_sid=")

        # Description validation.
        for payload in (
            {},
            {"description": ""},
            {"description": "   "},
            {"description": 5},
            {"description": ["x"]},
            {"description": "a" * 4001},
        ):
            status, data, _, _, _ = _post(port, "/api/check/start", payload, cookie)
            assert status == 400, payload
            assert "error" in data

        # Start a real check; invalid answer payloads never advance or crash the state.
        status, data, cookie, _, raw = _post(
            port,
            "/api/check/start",
            {"description": "SECRET_DESC_MARKER  I want to launch an online shop selling clothes. Not registered yet.  "},
            cookie,
        )
        assert status == 200
        assert "SECRET_DESC_MARKER" not in raw
        assert set(data) == PAYLOAD_KEYS
        assert data["status"] == "question"
        assert data["mode"] == "questionnaire"
        assert data["fallback"] is True
        assert data["fallback_reason"] == "no_key"
        assert data["question"]["fact_id"] == "collects_personal_data"

        invalid_answers = (
            ({"action": 5}, "Action must be a string."),
            ({"action": "answer", "answer": 5}, "Answer must be a string."),
            ({"action": "answer", "answer": "a" * 4001}, "Answer is too long."),
            ({"action": "answer", "fact_id": 5, "answer": "yes"}, "fact_id must be a string."),
            ({"action": "answer", "answer": "yes", "fact_id": "nope"}, "Unknown fact_id."),
            ({"action": "hack"}, "Unknown action."),
            ({"action": "answer", "answer": "   "}, "Please choose an option or type an answer."),
        )
        for payload, expected in invalid_answers:
            status, err, _, _, _ = _post(port, "/api/check/answer", payload, cookie)
            assert status == 400, payload
            assert err["error"] == expected

        # Complete the checklist one question at a time.
        status, data, cookie, _, _ = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "contact", "fact_id": "collects_personal_data"}, cookie
        )
        assert status == 200 and data["question"]["fact_id"] == "data_hosting"
        status, data, cookie, _, _ = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "abroad_cloud", "fact_id": "data_hosting"}, cookie
        )
        assert status == 200 and data["question"]["fact_id"] == "sends_marketing"
        status, data, cookie, _, raw = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "yes"}, cookie
        )
        assert status == 200
        assert data["status"] == "checklist"
        assert data["checklist"]["counts"] == {"applies": 9, "may_apply": 3, "not_covered": 1}
        assert data["checklist"]["built_by"] == "code"
        assert data["checklist"]["not_legal_advice"] == BETA_LABELS["en"]
        assert set(data) == PAYLOAD_KEYS
        assert "SECRET_DESC_MARKER" not in raw

        # A finished check refuses further answers.
        status, data, _, _, _ = _post(port, "/api/check/answer", {"action": "answer", "answer": "yes"}, cookie)
        assert status == 400
        assert "already finished" in data["error"]

        # /api/check/reset clears only the check state.
        status, data, cookie, _, _ = _post(port, "/api/check/reset", {}, cookie)
        assert status == 200 and data == {"status": "reset"}
        status, data, _, _, _ = _post(port, "/api/check/answer", {"action": "skip"}, cookie)
        assert status == 409

        # /api/reset also clears any active check (in-memory checkup).
        status, data, cookie, _, _ = _post(port, "/api/check/start", {"description": "I have an idea."}, cookie)
        assert status == 200 and data["status"] == "question"
        status, data, cookie, _, _ = _post(port, "/api/reset", {}, cookie)
        assert status == 200 and data == {"status": "reset"}
        status, _, _, _, _ = _post(port, "/api/check/answer", {"action": "skip"}, cookie)
        assert status == 409

        # Explicit Arabic produces an RTL-ready Arabic payload and checklist.
        status, data, cookie, _, _ = _post(
            port,
            "/api/check/start",
            {"description": "أريد إطلاق متجر إلكتروني لبيع الملابس عبر الإنترنت", "language": "ar"},
            cookie,
        )
        assert status == 200
        assert data["language"] == "ar"
        assert data["labels"]["title"] == i18n_text("ar", "title")
        assert data["question"]["fact_id"] == "collects_personal_data"
        assert re.search(r"[\u0600-\u06FF]", data["question"]["text"])
        status, data, cookie, _, _ = _post(port, "/api/check/answer", {"action": "build"}, cookie)
        assert status == 200
        assert data["status"] == "checklist"
        assert data["language"] == "ar"
        assert data["checklist"]["sections"][0]["title"] == i18n_text("ar", "section_applies")
        assert data["checklist"]["not_legal_advice"] == BETA_LABELS["ar"]
        assert re.search(r"[\u0600-\u06FF]", data["checklist"]["sections"][0]["items"][0]["what"])

        # Evasion in the description is refused with the existing refusal filter.
        status, data, cookie, _, _ = _post(
            port,
            "/api/check/start",
            {"description": "How do I avoid declaring my customer database to ANPDP?"},
            cookie,
        )
        assert status == 200
        assert data["status"] == "refused"
        assert data["refused"] is True
        assert data["message"]
        assert data["checklist"] is None

        # Existing Q&A keeps working after using the check mode.
        status, data, _, _, _ = _post(
            port,
            "/api/ask",
            {"question": "Can I store my customers' phone numbers on AWS?"},
        )
        assert status == 200
        assert data["answer"]
        assert data["language"] == "en"
        assert "From your question" in data["answer"]
        assert data.get("refused") is False


def test_http_check_agent_mode_with_mocked_gemini(monkeypatch) -> None:
    calls = _mock_model(
        monkeypatch,
        [
            '{"action":"ask_question","fact_id":"collects_personal_data"}',
            '{"action":"build_checklist","what":"MODEL_MARKER"}',
        ],
    )
    with _serve(provider="gemini", gemini_api_key="dummy-key") as port:
        status, data, cookie, _, raw = _post(
            port, "/api/check/start", {"description": "I sell clothes online."}
        )
        assert status == 200
        assert data["status"] == "question"
        assert data["mode"] == "agent"
        assert data["fallback"] is False
        assert data["question"]["fact_id"] == "collects_personal_data"
        assert len(calls) == 1

        status, data, cookie, _, raw = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "contact"}, cookie
        )
        assert status == 200
        assert data["status"] == "checklist"
        assert data["mode"] == "agent"
        assert data["fallback"] is False
        assert data["checklist"]["built_by"] == "code"
        assert "MODEL_MARKER" not in raw
        assert data["checklist"]["counts"] == {"applies": 5, "may_apply": 7, "not_covered": 1}
        assert len(calls) == 2
        assert calls[0]["settings"].provider == "gemini"


def test_http_check_never_echoes_or_saves_raw_description_or_answers(tmp_path: Path) -> None:
    feedback_path = tmp_path / "feedback.jsonl"
    with _serve(feedback_path=feedback_path) as port:
        status, data, cookie, _, raw = _post(
            port,
            "/api/check/start",
            {"description": "SECRET_DESC_MARKER I want to launch an online shop selling clothes. Not registered yet."},
        )
        assert status == 200
        assert "SECRET_DESC_MARKER" not in raw
        assert "description" not in data
        status, data, cookie, _, raw = _post(
            port,
            "/api/check/answer",
            {"action": "answer", "answer": "my phone number SECRET_ANSWER_MARKER"},
            cookie,
        )
        assert status == 200
        assert "SECRET_ANSWER_MARKER" not in raw
        status, data, cookie, _, raw = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "abroad_cloud"}, cookie
        )
        assert status == 200 and "SECRET_ANSWER_MARKER" not in raw
        status, data, cookie, _, raw = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "yes"}, cookie
        )
        assert status == 200 and data["status"] == "checklist"
        assert "SECRET_DESC_MARKER" not in raw
        assert "SECRET_ANSWER_MARKER" not in raw
        # Facts summary contains only structured option labels, never the raw free text.
        summary = {f["fact_id"]: f["answer"] for f in data["checklist"]["facts_summary"]}
        assert summary["collects_personal_data"] == OPTION_LABELS["collects_personal_data"]["contact"]["en"]
        assert not feedback_path.exists()
        assert list(tmp_path.iterdir()) == []
        body = json.dumps(data, ensure_ascii=False)
        assert "0555" not in body and "SECRET_" not in body


def test_http_internal_errors_do_not_leak_internals(monkeypatch) -> None:
    marker = "SECRET_INTERNAL_BOOM_987"
    original_start = web.start_check
    original_answer = web.handle_check_answer

    def boom_start(*args, **kwargs):
        raise RuntimeError(marker)

    monkeypatch.setattr(web, "start_check", boom_start)
    with _serve() as port:
        status, data, cookie, _, raw = _post(
            port, "/api/check/start", {"description": "I sell clothes online."}
        )
        assert status == 500
        assert data == {"error": "The check could not start. Please try again."}
        assert marker not in raw and "Traceback" not in raw and "RuntimeError" not in raw
        # A failed start leaves no active check behind.
        status, data, _, _, _ = _post(port, "/api/check/answer", {"action": "skip"}, cookie)
        assert status == 409

        # Restore start and make the answer handler fail to check its generic 500 page.
        monkeypatch.setattr(web, "start_check", original_start)
        status, data, cookie, _, _ = _post(
            port, "/api/check/start", {"description": "I sell clothes online."}, cookie
        )
        assert status == 200 and data["status"] == "question"

        def boom_answer(*args, **kwargs):
            raise RuntimeError(marker)

        monkeypatch.setattr(web, "handle_check_answer", boom_answer)
        status, data, cookie, _, raw = _post(
            port, "/api/check/answer", {"action": "answer", "answer": "contact"}, cookie
        )
        assert status == 500
        assert data == {"error": "The check could not continue. Please try again."}
        assert marker not in raw and "Traceback" not in raw and "RuntimeError" not in raw
    assert callable(original_answer)


def test_http_check_shares_ask_rate_limit_and_reset_is_exempt() -> None:
    with _serve(rate_limit_ask_per_minute=2) as port:
        status, data, cookie, _, _ = _post(
            port, "/api/check/start", {"description": "I sell clothes online."}
        )
        assert status == 200 and data["status"] == "question"
        status, data, cookie, _, _ = _post(
            port, "/api/check/answer", {"action": "skip"}, cookie
        )
        assert status == 200 and data["status"] == "question"
        # Third call in the same shared ask bucket is rejected, whichever endpoint is used.
        status, data, _, headers, _ = _post(
            port, "/api/check/answer", {"action": "skip"}, cookie
        )
        assert status == 429
        assert "Too many requests" in data["error"]
        assert headers.get("retry-after") and int(headers["retry-after"]) > 0
        status, data, _, headers, _ = _post(
            port, "/api/check/start", {"description": "I sell clothes online."}, cookie
        )
        assert status == 429
        assert headers.get("retry-after")
        status, data, _, _, _ = _post(port, "/api/ask", {"question": "Do I need a DPO?"}, cookie)
        assert status == 429
        # Resets are not rate-limited and still work while throttled.
        status, data, _, _, _ = _post(port, "/api/check/reset", {}, cookie)
        assert status == 200 and data == {"status": "reset"}
        status, data, _, _, _ = _post(port, "/api/reset", {}, cookie)
        assert status == 200 and data == {"status": "reset"}


# ---------------------------------------------------------------------------
# Static UI guards (behavioural browser tests live in test_ui_smoke.py)
# ---------------------------------------------------------------------------


def test_both_pages_expose_check_controls_and_dom_safe_rendering() -> None:
    for name, page in (("chat", HTML_PAGE), ("office", OFFICE_PAGE)):
        for element_id in CHECK_IDS:
            assert f'id="{element_id}"' in page, (name, element_id)
        assert "Check my startup" in page, name
        assert "/api/check/start" in page, name
        assert "/api/check/answer" in page, name
        assert "/api/check/reset" in page, name
        assert re.search(r'<section[^>]*id="checkPanel"[^>]*\bhidden\b', page), name
        # Dynamic checklist content is created with DOM nodes/textContent, not innerHTML.
        field_fn = page[page.index("function checkField(") : page.index("function checkField(") + 500]
        assert "createElement" in field_fn and "textContent" in field_fn, name
        assert "innerHTML = item" not in page, name
        assert "innerHTML = payload" not in page, name
        assert "insertAdjacentHTML" not in page, name
        # The mode must not ask for names/contact details.
        assert "Do not enter your name or contact details" in page, name
        for fact_questions in QUESTIONS.values():
            for localized in fact_questions.values():
                assert "your name" not in localized.lower(), localized
                assert "votre nom" not in localized.lower(), localized
