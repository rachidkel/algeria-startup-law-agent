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
from src.obligations import ROUTING_TOPIC_LABELS, TOPIC_DUTIES, detect_topics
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
MEDICAL_DESC = (
    "I run a medical app that stores patient health records on AWS. Users pay online."
)
CLOTHES_DELIVERY_DESC = "I sell clothes and deliver them to customers."
BAKERY_DESC = "I have a bakery and deliver orders in Algiers."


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
    assert "not_legal_advice" not in res
    assert "not_legal_advice" not in res["labels"]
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
    assert checklist["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
    assert sum(checklist["counts"].values()) == len(CHECKLIST_TOPICS) - 2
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
    assert _section_topics(checklist, "may_apply") == ["auto_entrepreneur"]
    assert _section_topics(checklist, "not_covered") == ["crypto", "data_sensitive"]
    assert "not_legal_advice" not in checklist
    assert checklist["disclaimer"] == i18n_text("en", "final_disclaimer")
    assert [f["fact_id"] for f in checklist["facts_summary"]] == list(FACT_ORDER)
    assert "Applies to you: 9" in final["message"]
    assert "May apply — ask a lawyer: 1" in final["message"]
    assert "Not covered: 2" in final["message"]

    # SAS and the Startup label are hidden when the user never mentioned them.
    all_topics = [
        item["topic_id"] for section in checklist["sections"] for item in section["items"]
    ]
    assert "sas" not in all_topics and "startup_label" not in all_topics
    # Uncertain items are grouped into short localized sub-sections.
    may_section = checklist["sections"][1]
    assert [(g["id"], g["title"], [i["topic_id"] for i in g["items"]]) for g in may_section["groups"]] == [
        ("company", i18n_text("en", "group_company"), ["auto_entrepreneur"]),
    ]
    # "Not covered" no longer says "No specific risk".
    not_covered_section = checklist["sections"][2]
    for item in not_covered_section["items"]:
        assert item["risk"] == "Not assessed as applicable from your answers."
        assert "No specific risk" not in item["risk"]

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
    assert checklist["counts"] == {"applies": 7, "may_apply": 1, "not_covered": 4}
    assert _section_topics(checklist, "applies") == [
        "ecommerce",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
    ]
    # Mixed data may include sensitive data: it stays under "May apply" with the Art. 18 warning.
    assert _section_topics(checklist, "may_apply") == ["data_sensitive"]
    sensitive = checklist["sections"][1]["items"][0]
    assert sensitive["topic_id"] == "data_sensitive"
    assert i18n_text("en", "why_sensitive_mixed").split("{")[0] in sensitive["why"]
    assert "Art. 18" in sensitive["why"]
    assert "Art. 18" in sensitive["what"] and "see a lawyer" in sensitive["what"].lower()
    assert "Art. 57" in sensitive["risk"]
    assert _section_topics(checklist, "not_covered") == [
        "crypto",
        "company_creation",
        "auto_entrepreneur",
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
    assert checklist["counts"] == {"applies": 1, "may_apply": 0, "not_covered": 11}
    assert _section_topics(checklist, "applies") == ["crypto"]
    assert _section_topics(checklist, "may_apply") == []
    assert len(_section_topics(checklist, "not_covered")) == 11
    assert checklist["sections"][1]["groups"] == []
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
    assert checklist["counts"] == {"applies": 0, "may_apply": 11, "not_covered": 1}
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
        if item["topic_id"] != "auto_entrepreneur":
            assert item["why"].startswith(unanswered_why.split("{")[0])
            assert missing_reason in item["why"]
    assert any(i["topic_id"] == "ecommerce" for i in may_items)
    # The 11 uncertain items are grouped into short sections: online, company, data.
    groups = checklist["sections"][1]["groups"]
    assert [g["id"] for g in groups] == ["online", "company", "data"]
    assert [g["title"] for g in groups] == [
        i18n_text("en", "group_online"),
        i18n_text("en", "group_company"),
        i18n_text("en", "group_data"),
    ]
    grouped_topics = [i["topic_id"] for g in groups for i in g["items"]]
    assert grouped_topics == [i["topic_id"] for i in may_items]
    assert "data_sensitive" in [i["topic_id"] for g in groups if g["id"] == "data" for i in g["items"]]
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
    assert checklist["counts"] == {"applies": 1, "may_apply": 10, "not_covered": 1}
    assert _section_topics(checklist, "applies") == ["ecommerce"]
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    may = set(_section_topics(checklist, "may_apply"))
    assert {
        "company_creation",
        "auto_entrepreneur",
        "data_sensitive",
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
    assert checklist["counts"] == {"applies": 0, "may_apply": 0, "not_covered": 12}
    assert _section_topics(checklist, "applies") == []
    assert _section_topics(checklist, "may_apply") == []
    not_covered = set(_section_topics(checklist, "not_covered"))
    assert {
        "crypto",
        "ecommerce",
        "company_creation",
        "auto_entrepreneur",
        "data_sensitive",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    } == not_covered
    assert "sas" not in not_covered and "startup_label" not in not_covered
    # No "No specific risk" wording remains, even when every topic is not covered.
    for item in checklist["sections"][2]["items"]:
        assert item["risk"] == "Not assessed as applicable from your answers."


def test_medical_app_sensitive_data_is_flagged_and_checked_first() -> None:
    extracted = extract_facts(MEDICAL_DESC)
    assert extracted["facts"] == {
        "business_activity": "saas",
        "sells_online": "yes",
        "collects_personal_data": "sensitive",
        "data_hosting": "abroad_cloud",
        "sends_marketing": None,
        "company_form": None,
    }
    assert extracted["label_intent"] is False

    state = new_check_state(MEDICAL_DESC)
    res = _drain(state, _offline(), {"sends_marketing": "no", "company_form": "not_created"})
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
    assert _section_topics(checklist, "applies") == [
        "data_sensitive",
        "ecommerce",
        "company_creation",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
    ]
    assert _section_topics(checklist, "may_apply") == ["auto_entrepreneur"]
    assert _section_topics(checklist, "not_covered") == ["crypto", "data_marketing"]

    sensitive = checklist["sections"][0]["items"][0]
    assert sensitive["topic_id"] == "data_sensitive"
    assert sensitive["status"] == "applies"
    assert "prohibited" in sensitive["what"].lower()
    assert "Art. 18" in sensitive["what"]
    assert "see a lawyer" in sensitive["what"].lower()
    assert "Art. 57" in sensitive["risk"]
    assert "2–5 years" in sensitive["risk"]
    assert "200,000–500,000" in sensitive["risk"]
    assert sensitive["articles"] == ["18-07 18", "18-07 57"]
    assert sensitive["source"] == "Law 18-07 (Arts. 18, 57)"
    assert [(a["law_code"], a["article"]) for a in sensitive["source_articles"]] == [
        ("18-07", "18"),
        ("18-07", "57"),
    ]
    assert all(a["title"] for a in sensitive["source_articles"])
    assert [(g["id"], [i["topic_id"] for i in g["items"]]) for g in checklist["sections"][1]["groups"]] == [
        ("company", ["auto_entrepreneur"])
    ]

    # The sensitive-data item is first, localized and keeps Arts. 18/57 in all four languages.
    needles = {
        "en": ("prohibited", "art. 18", "see a lawyer", "art. 57", "2–5 years", "200,000–500,000"),
        "fr": ("interdit", "art. 18", "avocat", "art. 57", "2 à 5 ans", "200 000 à 500 000"),
        "ar": ("محظورة", "المادة 18", "استشر محامياً", "المادة 57", "2 إلى 5 سنوات", "200,000 إلى 500,000"),
        "ary-dz": ("محظورة", "المادة 18", "استشر محامياً", "المادة 57", "2 إلى 5 سنوات", "200,000 إلى 500,000"),
    }
    for lang in LANGS:
        st = new_check_state(MEDICAL_DESC, language=lang)
        res = start_check(st, _offline())
        guard = 0
        while res["status"] == "question" and guard < 15:
            guard += 1
            fid = res["question"]["fact_id"]
            if fid == "sends_marketing":
                res = handle_check_answer(st, _offline(), answer="no")
            elif fid == "company_form":
                res = handle_check_answer(st, _offline(), answer="not_created")
            else:
                res = handle_check_answer(st, _offline(), action="skip")
        assert res["status"] == "checklist", lang
        cl = res["checklist"]
        assert cl["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
        assert _section_topics(cl, "applies")[0] == "data_sensitive"
        item = cl["sections"][0]["items"][0]
        assert item["topic_id"] == "data_sensitive"
        assert item["title"] == TOPIC_NAMES["data_sensitive"][lang]
        assert item["articles"] == ["18-07 18", "18-07 57"]
        assert item["law_code"] == "18-07"
        assert [(a["law_code"], a["article"]) for a in item["source_articles"]] == [
            ("18-07", "18"),
            ("18-07", "57"),
        ]
        assert all(a["title"] for a in item["source_articles"])
        assert "18" in item["what"] and "18" in item["source"] and "57" in item["source"]
        what_risk = (item["what"] + " " + item["risk"]).lower()
        for needle in needles[lang]:
            assert needle.lower() in what_risk, (lang, needle, what_risk)
        for not_item in cl["sections"][2]["items"]:
            assert not_item["risk"] == i18n_text(lang, "not_covered_risk")


def test_clothing_seller_delivers_and_states_no_data_collected() -> None:
    deliver = extract_facts(CLOTHES_DELIVERY_DESC)
    assert deliver["facts"]["business_activity"] == "ecommerce"
    assert deliver["facts"]["sells_online"] == "yes"
    assert deliver["facts"]["collects_personal_data"] is None

    for desc in (
        "I sell clothes online and I don't collect any data.",
        "I sell clothes online and I don’t collect any data.",
    ):
        extracted = extract_facts(desc)
        assert extracted["facts"]["business_activity"] == "ecommerce"
        assert extracted["facts"]["sells_online"] == "yes"
        assert extracted["facts"]["collects_personal_data"] == "none"

    state = new_check_state(CLOTHES_DELIVERY_DESC)
    res = _drain(
        state,
        _offline(),
        {"collects_personal_data": "none", "company_form": "not_created"},
    )
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 2, "may_apply": 1, "not_covered": 9}
    assert _section_topics(checklist, "applies") == ["ecommerce", "company_creation"]
    assert _section_topics(checklist, "may_apply") == ["auto_entrepreneur"]
    assert _section_topics(checklist, "not_covered") == [
        "crypto",
        "data_sensitive",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
        "data_transfer",
        "hosting_contract",
        "data_marketing",
    ]
    assert [(g["id"], [i["topic_id"] for i in g["items"]]) for g in checklist["sections"][1]["groups"]] == [
        ("company", ["auto_entrepreneur"])
    ]

    # The explicit "I don't collect any data" statement skips the data questions.
    state = new_check_state("I sell clothes online and I don't collect any data.")
    res = start_check(state, _offline())
    assert res["status"] == "question" and res["question"]["fact_id"] == "company_form"
    res = handle_check_answer(state, _offline(), answer="not_created")
    assert res["status"] == "checklist"
    checklist = res["checklist"]
    assert checklist["counts"] == {"applies": 2, "may_apply": 1, "not_covered": 9}
    assert _section_topics(checklist, "applies") == ["ecommerce", "company_creation"]
    assert _section_topics(checklist, "not_covered")[0:2] == ["crypto", "data_sensitive"]
    for item in checklist["sections"][2]["items"]:
        assert item["risk"] == "Not assessed as applicable from your answers."


def test_bakery_delivery_is_not_online_selling() -> None:
    plain = extract_facts("I have a bakery.")
    assert plain["facts"]["business_activity"] == "other"
    assert plain["facts"]["sells_online"] is None
    # Delivering orders is not the same as selling online; the question is still asked.
    delivery = extract_facts(BAKERY_DESC)
    assert delivery["facts"]["business_activity"] == "other"
    assert delivery["facts"]["sells_online"] is None
    store = extract_facts(
        "I run a bakery and sell bread and pastries; customers pick up in store."
    )
    assert store["facts"]["business_activity"] == "other"
    assert store["facts"]["sells_online"] is None

    answers = {
        "sells_online": "no",
        "collects_personal_data": "contact",
        "data_hosting": "algeria_self",
        "sends_marketing": "no",
        "company_form": "not_created",
    }
    for desc in (
        BAKERY_DESC,
        "I run a bakery and sell bread and pastries; customers pick up in store.",
    ):
        state = new_check_state(desc)
        res = _drain(state, _offline(), answers)
        checklist = res["checklist"]
        assert checklist["counts"] == {"applies": 5, "may_apply": 1, "not_covered": 6}
        assert _section_topics(checklist, "applies") == [
            "company_creation",
            "data_consent",
            "data_declare",
            "data_protect",
            "data_dpo",
        ]
        assert _section_topics(checklist, "may_apply") == ["auto_entrepreneur"]
        assert _section_topics(checklist, "not_covered") == [
            "crypto",
            "ecommerce",
            "data_sensitive",
            "data_transfer",
            "hosting_contract",
            "data_marketing",
        ]
        sensitive = next(
            item
            for item in checklist["sections"][2]["items"]
            if item["topic_id"] == "data_sensitive"
        )
        assert sensitive["status"] == "not_covered"
        assert sensitive["risk"] == "Not assessed as applicable from your answers."
        assert [(g["id"], [i["topic_id"] for i in g["items"]]) for g in checklist["sections"][1]["groups"]] == [
            ("company", ["auto_entrepreneur"])
        ]
        all_topics = [
            item["topic_id"] for section in checklist["sections"] for item in section["items"]
        ]
        assert "sas" not in all_topics and "startup_label" not in all_topics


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


def test_unsure_statements_are_asked_not_guessed_and_sensitive_wins_over_mixed() -> None:
    # Free text that sounds unsure is never turned into a firm answer or "no".
    assert normalize_answer("collects_personal_data", "maybe I collect phone numbers") == "not_sure"
    assert normalize_answer("collects_personal_data", "probably I collect phone numbers") == "not_sure"
    assert normalize_answer("sells_online", "maybe") == "not_sure"
    assert normalize_answer("sends_marketing", "maybe we send SMS") == "not_sure"
    assert normalize_answer("data_hosting", "probably AWS") == "not_sure"
    assert normalize_answer("company_form", "je pense EURL") == "not_sure"
    assert normalize_answer("collects_personal_data", "not sure what I collect") == "not_sure"
    # Explicit statements are still extracted; raw option keys pass through.
    assert normalize_answer("collects_personal_data", "I don't collect any data") == "none"
    assert normalize_answer("collects_personal_data", "we collect no personal data") == "none"
    assert normalize_answer("company_form", "SAS") == "sas"
    # Sensitive data wins over any other kind; "mixed" is only for non-sensitive kinds.
    assert normalize_answer("collects_personal_data", "patient health records and phone numbers") == "sensitive"
    assert normalize_answer("collects_personal_data", "phone numbers and payments") == "mixed"

    unsure = extract_facts("I sell clothes online and I probably collect phone numbers.")
    assert unsure["facts"]["business_activity"] == "ecommerce"
    assert unsure["facts"]["sells_online"] == "yes"
    assert unsure["facts"]["collects_personal_data"] is None
    assert unsure["facts"]["data_hosting"] is None
    mixed = extract_facts("I sell clothes online and maybe I collect phone numbers.")
    assert mixed["facts"]["collects_personal_data"] is None
    sensitive = extract_facts("I have an app. We collect health data and phone numbers.")
    assert sensitive["facts"]["collects_personal_data"] == "sensitive"
    none = extract_facts("I sell clothes online and don't collect any data.")
    assert none["facts"]["collects_personal_data"] == "none"
    # A business that merely sells health/medical products is not assumed to process health data.
    assert extract_facts("I sell medical equipment online.")["facts"]["collects_personal_data"] is None
    assert extract_facts("I sell health supplements online.")["facts"]["collects_personal_data"] is None
    assert normalize_answer("collects_personal_data", "medical records") == "sensitive"
    assert normalize_answer("collects_personal_data", "patients") == "not_sure"


def test_unsure_free_text_answer_is_confirmed_once_before_recording() -> None:
    label = FACT_LABELS["collects_personal_data"]["en"]
    state = new_check_state("I sell clothes online.")
    res = start_check(state, _offline())
    assert res["status"] == "question"
    assert res["question"]["fact_id"] == "collects_personal_data"
    assert "confirm" not in res["question"]
    assert res["steps"][-1] == i18n_text("en", "step_asking").format(topic=label)

    unsure = handle_check_answer(state, _offline(), answer="maybe I collect phone numbers")
    assert unsure["status"] == "question"
    assert unsure["question"]["fact_id"] == "collects_personal_data"
    assert unsure["question"]["confirm"] is True
    assert unsure["question"]["text"].startswith(i18n_text("en", "confirm_prompt"))
    assert unsure["message"] == i18n_text("en", "confirm_prompt")
    assert unsure["steps"] == [i18n_text("en", "step_confirm").format(topic=label)]
    assert state["facts"]["collects_personal_data"] is None
    assert state["confirm_fact"] == "collects_personal_data"

    confirmed = handle_check_answer(state, _offline(), answer="contact")
    assert confirmed["status"] == "question"
    assert confirmed["question"]["fact_id"] == "data_hosting"
    assert "confirm" not in confirmed["question"]
    assert state["facts"]["collects_personal_data"] == "contact"
    assert state["confirm_fact"] is None
    assert confirmed["steps"][0] == i18n_text("en", "step_answered").format(
        topic=f"{label}: {OPTION_LABELS['collects_personal_data']['contact']['en']}"
    )
    assert confirmed["message"] == i18n_text("en", "question_preamble")

    # Choosing "Not sure" on the confirmation keeps the fact uncertain, never "no".
    state = new_check_state("I sell clothes online.")
    start_check(state, _offline())
    handle_check_answer(state, _offline(), answer="maybe I collect phone numbers")
    nxt = handle_check_answer(state, _offline(), answer="not_sure")
    assert nxt["status"] == "question"
    assert nxt["question"]["fact_id"] == "data_hosting"
    assert "confirm" not in nxt["question"]
    assert state["facts"]["collects_personal_data"] == "not_sure"
    assert state["confirm_fact"] is None
    assert nxt["steps"][0] == i18n_text("en", "step_answered").format(
        topic=f"{label}: {OPTION_LABELS['collects_personal_data']['not_sure']['en']}"
    )

    # An explicit "Not sure" button/key is accepted directly, without a confirmation round.
    state = new_check_state("I sell clothes online.")
    start_check(state, _offline())
    direct = handle_check_answer(state, _offline(), answer="not_sure")
    assert direct["status"] == "question"
    assert direct["question"]["fact_id"] == "data_hosting"
    assert "confirm" not in direct["question"]
    assert state["facts"]["collects_personal_data"] == "not_sure"
    assert direct["steps"] == [
        i18n_text("en", "step_answered").format(
            topic=f"{label}: {OPTION_LABELS['collects_personal_data']['not_sure']['en']}"
        ),
        i18n_text("en", "step_asking").format(topic=FACT_LABELS["data_hosting"]["en"]),
    ]

    # Skipping during confirmation keeps the fact unknown and clears the confirmation.
    state = new_check_state("I sell clothes online.")
    start_check(state, _offline())
    handle_check_answer(state, _offline(), answer="maybe I collect phone numbers")
    skipped = handle_check_answer(state, _offline(), action="skip")
    assert skipped["status"] == "question"
    assert skipped["question"]["fact_id"] == "data_hosting"
    assert state["facts"]["collects_personal_data"] is None
    assert state["confirm_fact"] is None
    assert "collects_personal_data" in state["skipped"]


def test_sensitive_data_qa_warns_and_cites_articles_18_and_57_in_four_languages() -> None:
    agent = StartupLawAgent(_offline())
    cases = {
        "en": (
            "Can my medical app store patient health data?",
            ("prohibited", "art. 18", "see a lawyer before collecting it"),
            ("art. 57", "2–5 years", "200,000–500,000"),
        ),
        "fr": (
            "Puis-je collecter des données de santé dans mon application ?",
            ("interdit", "art. 18", "consultez un avocat"),
            ("art. 57", "2 à 5 ans", "200 000 à 500 000"),
        ),
        "ar": (
            "هل يمكنني جمع بيانات صحية عن الزبائن في تطبيقي؟",
            ("محظورة", "المادة 18", "استشر محامياً"),
            ("المادة 57", "2 إلى 5 سنوات", "200,000 إلى 500,000"),
        ),
        "ary-dz": (
            "واش نقدر نجمع بيانات صحية على الزبائن؟",
            ("محظورة", "المادة 18", "استشر محامياً"),
            ("المادة 57", "2 إلى 5 سنوات", "200,000 إلى 500,000"),
        ),
    }
    for lang, (question, first_needles, third_needles) in cases.items():
        assert detect_topics(question)[0] == "data_sensitive", (lang, detect_topics(question))
        response = agent.ask(question, history=[])
        assert response.language == lang
        assert response.refused is False
        lines = response.answer.splitlines()
        assert len(lines) == 4, (lang, response.answer)
        first = lines[0].lower()
        third = lines[2].lower()
        for needle in first_needles:
            assert needle.lower() in first, (lang, needle, lines[0])
        for needle in third_needles:
            assert needle.lower() in third, (lang, needle, lines[2])
        assert any("18-07 (Art. 18)" in c for c in response.citations), (lang, response.citations)
        assert any("18-07 (Art. 57)" in c for c in response.citations), (lang, response.citations)
        assert "18" in lines[3] and "57" in lines[3], (lang, lines[3])
    # A health-data question that also mentions foreign hosting routes to sensitive data first.
    assert detect_topics("Can I store health data on AWS?")[0] == "data_sensitive"
    # Selling medical equipment is not a sensitive-data question.
    assert "data_sensitive" not in detect_topics("Can I sell medical equipment online?")
    assert "data_sensitive" not in detect_topics("Puis-je vendre du matériel médical en ligne ?")


def test_health_data_terms_are_sensitive_in_qa_four_languages() -> None:
    agent = StartupLawAgent(_offline())
    cases = {
        "en": [
            "Can my app collect users' blood type?",
            "Can my app collect users' heart rate?",
            "Can my app collect users' illness?",
            "Can my app collect users' illnesses?",
            "Can my app collect users' disease?",
        ],
        "fr": [
            "Puis-je collecter le groupe sanguin des utilisateurs ?",
            "Puis-je collecter le rythme cardiaque de mes clients ?",
            "Puis-je collecter les maladies de mes clients ?",
            "Puis-je conserver les dossiers des malades dans ma clinique ?",
        ],
        "ar": [
            "هل يمكنني جمع فصيلة الدم للمستخدمين؟",
            "هل يمكنني جمع معدل ضربات القلب للزبائن؟",
            "هل يمكنني جمع معلومات عن الأمراض؟",
        ],
        "ary-dz": [
            "واش نقدر نجمع فصيلة دم الزبائن؟",
            "واش نقدر نجمع نبضات القلب تاع الزبائن؟",
            "واش نقدر نجمع معلومات على المرضى؟",
        ],
    }
    needles = {
        "en": ("prohibited", "exception in art. 18", "see a lawyer before collecting it"),
        "fr": ("interdit", "exception de l'art. 18", "consultez un avocat"),
        "ar": ("محظورة", "استثناء من المادة 18", "استشر محامياً"),
        "ary-dz": ("محظورة", "استثناء من المادة 18", "استشر محامياً"),
    }
    for lang, questions in cases.items():
        for question in questions:
            assert detect_topics(question)[0] == "data_sensitive", (lang, question, detect_topics(question))
            response = agent.ask(question, history=[])
            assert response.language == lang, (lang, question, response.language)
            assert response.refused is False
            first = response.answer.splitlines()[0].lower()
            for needle in needles[lang]:
                assert needle.lower() in first, (lang, question, needle, first)
            assert any("18-07 (Art. 18)" in c for c in response.citations), (lang, question)
            assert any("18-07 (Art. 57)" in c for c in response.citations), (lang, question)


def test_health_data_terms_are_sensitive_in_check_my_startup() -> None:
    for phrase in ("blood type", "heart rate", "illness", "illnesses", "disease", "diseases"):
        assert normalize_answer("collects_personal_data", phrase) == "sensitive", phrase
    for phrase in (
        "groupe sanguin",
        "rythme cardiaque",
        "fréquence cardiaque",
        "maladie",
        "maladies",
        "dossiers des malades",
    ):
        assert normalize_answer("collects_personal_data", phrase) == "sensitive", phrase
    for phrase in ("فصيلة الدم", "معدل ضربات القلب", "نبضات القلب", "أمراض", "مرض", "ملفات المرضى"):
        assert normalize_answer("collects_personal_data", phrase) == "sensitive", phrase

    fitness = extract_facts("Fitness app tracking heart rate and illnesses")
    assert fitness["facts"]["collects_personal_data"] == "sensitive"
    clinic = extract_facts("Une clinique avec dossiers des malades")
    assert clinic["facts"]["collects_personal_data"] == "sensitive"

    # The checklist applies sensitive data first with the Art. 18 prohibition.
    state = new_check_state("Fitness app tracking heart rate and illnesses")
    res = _drain(state, _offline(), default="not_sure")
    assert res["status"] == "checklist"
    assert _section_topics(res["checklist"], "applies")[0] == "data_sensitive"
    sensitive = next(
        item
        for item in res["checklist"]["sections"][0]["items"]
        if item["topic_id"] == "data_sensitive"
    )
    what_risk = (sensitive["what"] + " " + sensitive["risk"]).lower()
    assert "prohibited" in what_risk and "art. 18" in what_risk


def test_negated_data_phrases_do_not_count_as_collection() -> None:
    cases = (
        ("no accounts", "A blog with no accounts"),
        ("without user accounts", "A blog without user accounts"),
        ("sans compte", "Un blog sans compte"),
        ("بدون حسابات", "مدونة بدون حسابات"),
        ("nothing about health", "A blog with nothing about health"),
    )
    for phrase, description in cases:
        assert normalize_answer("collects_personal_data", phrase) == "none", phrase
        extracted = extract_facts(description)
        assert extracted["facts"]["collects_personal_data"] == "none", description
        assert not any(topic.startswith("data_") for topic in detect_topics(description)), (
            description,
            detect_topics(description),
        )

    # A negated account phrase does not hide a positive data collection phrase.
    mixed = extract_facts("A blog with no accounts but we collect phone numbers")
    assert mixed["facts"]["collects_personal_data"] == "contact"
    # Negated health phrases never trigger the sensitive-data checklist item.
    health_neg = extract_facts("A blog with nothing about health")
    assert health_neg["facts"]["collects_personal_data"] != "sensitive"
    state = new_check_state("A blog with no accounts")
    res = _drain(state, _offline(), default="not_sure")
    assert "data_sensitive" in _section_topics(res["checklist"], "not_covered")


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
    for lang in LANGS:
        assert i18n_text(lang, "final_disclaimer").strip()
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
    assert len(LOOKUP_TOPICS) == len(set(LOOKUP_TOPICS)) == 28
    assert len(CHECKLIST_TOPICS) == len(set(CHECKLIST_TOPICS)) == 14
    for key in ("group_online", "group_company", "group_data", "group_crypto", "confirm_prompt"):
        assert set(STRINGS[key]) == set(LANGS)
        for lang in LANGS:
            assert STRINGS[key][lang].strip()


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
        assert "not_legal_advice" not in checklist
        assert checklist["disclaimer"] == i18n_text(lang, "final_disclaimer")
        assert checklist["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
        # sas and startup_label are hidden unless relevant (2 topics hidden here).
        assert sum(checklist["counts"].values()) == len(CHECKLIST_TOPICS) - 2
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
                assert item["source"] == (duty.checklist_refs_text(lang) or duty.law_code)
                assert item["law_code"] == duty.law_code
                assert item["articles"] == [
                    f"{law} {art}" for law, art in duty.checklist_articles()
                ]
                assert item["portals"] == list(duty.portals)
                expected_articles = {(law, art) for law, art in duty.checklist_articles()}
                for art in item["source_articles"]:
                    assert (art["law_code"], art["article"]) in expected_articles
                    assert art["title"]
                if section["id"] == "not_covered":
                    assert item["what"] == i18n_text(lang, "not_covered_what")
                    assert item["risk"] == i18n_text(lang, "not_covered_risk")
                else:
                    expected_what, expected_risk = duty.checklist_text(lang)
                    assert item["what"] == expected_what
                    assert item["risk"] == expected_risk
            # Uncertain items are grouped under localized, non-empty sub-sections.
            if section["id"] == "may_apply":
                groups = section["groups"]
                assert groups, lang
                assert [g["id"] for g in groups] == [
                    gid for gid in ("online", "company", "data", "crypto")
                    if any(g["id"] == gid for g in groups)
                ]
                assert sorted(i["topic_id"] for g in groups for i in g["items"]) == sorted(
                    i["topic_id"] for i in section["items"]
                )
                for group in groups:
                    assert group["title"] == i18n_text(lang, f"group_{group['id']}")
                    assert group["items"]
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
    assert final["checklist"]["counts"] == {"applies": 5, "may_apply": 5, "not_covered": 2}
    assert _section_topics(final["checklist"], "applies") == [
        "ecommerce",
        "data_consent",
        "data_declare",
        "data_protect",
        "data_dpo",
    ]
    assert _section_topics(final["checklist"], "not_covered") == ["crypto", "data_sensitive"]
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
    assert res["checklist"]["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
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
    assert _section_topics(res["checklist"], "may_apply") == ["auto_entrepreneur"]
    assert _section_topics(res["checklist"], "not_covered") == ["crypto", "data_sensitive"]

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
    assert checklist["counts"] == {"applies": 7, "may_apply": 1, "not_covered": 4}
    assert "data_transfer" in _section_topics(checklist, "applies")
    assert "data_marketing" not in _section_topics(checklist, "applies")
    assert _section_topics(checklist, "not_covered") == [
        "crypto",
        "company_creation",
        "auto_entrepreneur",
        "data_marketing",
    ]
    assert _section_topics(checklist, "may_apply") == ["data_sensitive"]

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
    assert res["checklist"]["counts"] == {"applies": 1, "may_apply": 0, "not_covered": 11}
    assert _section_topics(res["checklist"], "applies") == ["crypto"]
    assert len(_section_topics(res["checklist"], "not_covered")) == 11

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
    assert checklist["counts"] == {"applies": 0, "may_apply": 11, "not_covered": 1}
    assert _section_topics(checklist, "not_covered") == ["crypto"]
    assert "ecommerce" in _section_topics(checklist, "may_apply")
    assert "data_sensitive" in _section_topics(checklist, "may_apply")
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
    assert checklist["counts"] == {"applies": 1, "may_apply": 10, "not_covered": 1}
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
    assert checklist["counts"] == {"applies": 1, "may_apply": 10, "not_covered": 1}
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
    assert final["checklist"]["counts"] == {"applies": 1, "may_apply": 10, "not_covered": 1}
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
            assert item["source"] == (duty.checklist_refs_text("en") or duty.law_code)
            if section["id"] == "not_covered":
                assert item["what"] == i18n_text("en", "not_covered_what")
                assert item["risk"] == i18n_text("en", "not_covered_risk")
            else:
                assert item["what"] == duty.checklist_text("en")[0]
                assert item["risk"] == duty.checklist_text("en")[1]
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
        assert data["checklist"]["counts"] == {"applies": 9, "may_apply": 1, "not_covered": 2}
        assert data["checklist"]["built_by"] == "code"
        assert "not_legal_advice" not in data
        assert "not_legal_advice" not in data["checklist"]
        assert "not_legal_advice" not in data["labels"]
        assert data["checklist"]["disclaimer"] == i18n_text("en", "final_disclaimer")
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
        assert "not_legal_advice" not in data["checklist"]
        assert data["checklist"]["disclaimer"] == i18n_text("ar", "final_disclaimer")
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
        assert data["checklist"]["counts"] == {"applies": 5, "may_apply": 5, "not_covered": 2}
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
