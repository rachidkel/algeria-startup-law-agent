"""Tests for beta readiness: Gemini validation/retry/fallback, semantic evaluator,
held-out dataset support, and the new offline legal topics.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

import scripts.eval_answers as eval_answers
import src.answer_quality as answer_quality
import src.guardrails as guardrails
import src.llm_client as llm_client
from scripts.eval_answers import (
    build_readable_answers,
    check_direct_answer,
    check_duty_answer,
    evaluate_items,
    load_golden,
    load_heldout,
    summarize,
)
from src.agent import StartupLawAgent
from src.answer_quality import (
    answer_lines,
    check_four_line_format,
    check_language_purity,
    check_no_ellipsis,
    content_norm,
    validate_gemini_answer,
)
from src.config import BASE_DIR, Settings
from src.guardrails import build_refusal_message, detect_language, is_evasion_request
from src.llm_client import (
    _gemini_correction_prompt,
    _prepare_gemini_answer,
    generate_answer,
    normalize_short_answer,
)
from src.obligations import (
    ROUTING_TOPICS,
    TOPIC_DESCRIPTIONS,
    TOPIC_DUTIES,
    detect_topics,
    duties_for_topics,
    parse_topic_choice,
)
from src.query_planner import build_query_plan

EN_VALID = (
    "**From your question:** It depends on the ANPDP's prior authorization for the transfer of "
    "customer data abroad (Arts. 44–45 of Law 18-07).\n"
    "**What you must do:** Get the ANPDP's prior authorization and apply security measures "
    "(Arts. 44–45, 38).\n"
    "**If you don't:** Imprisonment and a fine may apply for transferring data abroad without "
    "authorization (Art. 67).\n"
    "**I got it from:** Law 18-07 (Arts. 44–45, 67) | espace-rt.anpdp.dz"
)

FR_VALID_WRONG_LANG = (
    "**D'après votre question :** Cela dépend : vous devez obtenir l'autorisation de l'ANPDP "
    "pour le transfert à l'étranger (Art. 44 de la loi 18-07).\n"
    "**Ce que vous devez faire :** Obtenez l'autorisation préalable de l'ANPDP et appliquez des "
    "mesures de sécurité (Art. 38).\n"
    "**Si vous ne le faites pas :** Une amende et une peine d'emprisonnement peuvent s'appliquer "
    "(Art. 67).\n"
    "**Je l'ai trouvé dans :** Loi 18-07 (Art. 44-45, 67) | espace-rt.anpdp.dz"
)

INCOMPLETE_EN = (
    "**From your question:** It depends on the ANPDP authorization.\n"
    "**I got it from:** Law 18-07 (Arts. 44–45)."
)

TRUNCATED_EN = (
    "**From your question:** It depends on the ANPDP authorization for the transfer...\n"
    "**What you must do:** Get the ANPDP's prior authorization before any transfer abroad.\n"
    "**If you don't:** A fine and imprisonment may apply (Art. 67).\n"
    "**I got it from:** Law 18-07 (Arts. 44–45, 67)."
)


@pytest.fixture(scope="module")
def offline_agent() -> StartupLawAgent:
    return StartupLawAgent(Settings(provider="offline", answer_cache_ttl_seconds=0))


def _gemini_generate(
    monkeypatch,
    replies: list,
    *,
    lang: str = "en",
    question: str = "Can I store my customers' phone numbers on AWS?",
):
    """Call generate_answer directly with a stubbed Gemini client and a delta collector."""
    calls: list[dict] = []

    def _fake(settings_arg, system_prompt, messages, on_delta=None):
        calls.append(
            {
                "messages": copy.deepcopy(messages),
                "on_delta": on_delta,
                "system_prompt": system_prompt,
            }
        )
        reply = replies[len(calls) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm_client, "_call_gemini_resilient", _fake)
    settings = Settings(
        provider="gemini", gemini_api_key="dummy-key", answer_cache_ttl_seconds=0
    )
    plan = build_query_plan(question, lang)
    deltas: list[str] = []
    selection_out: dict = {}
    answer, mode, reason = generate_answer(
        settings,
        "system prompt",
        question,
        [],
        plan,
        [],
        [],
        lang,
        [],
        on_delta=deltas.append,
        selection_out=selection_out,
    )
    return answer, mode, reason, deltas, calls, selection_out


def _gemini_agent(monkeypatch, topic_replies: list):
    """Build a Gemini-mode agent whose provider only returns the given topic JSON replies."""
    import src.agent as agent_mod

    captured_calls: list[dict] = []
    pending = list(topic_replies)

    def _fake(settings_arg, system_prompt, messages, on_delta=None):
        captured_calls.append(
            {
                "system_prompt": system_prompt,
                "messages": copy.deepcopy(messages),
                "on_delta": on_delta,
            }
        )
        if system_prompt == llm_client._EVASION_CLASSIFIER_PROMPT:
            return '{"evasion": false}'
        assert system_prompt == llm_client._TOPIC_SELECTOR_SYSTEM_PROMPT
        reply = pending.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm_client, "_call_gemini_resilient", _fake)
    # The agent imports classify_evasion_intent directly; force the safe verdict so the
    # stub above is used for the real topic-selector path.
    monkeypatch.setattr(agent_mod, "classify_evasion_intent", lambda settings, question: False)
    agent = StartupLawAgent(
        Settings(provider="gemini", gemini_api_key="dummy-key", answer_cache_ttl_seconds=0)
    )
    return agent, captured_calls, pending


def _assert_meaning(answer: str, groups: list[tuple[str, ...]], label: str) -> None:
    norm = content_norm(answer)
    missing = [
        group for group in groups if not any(content_norm(option) in norm for option in group)
    ]
    assert not missing, f"{label}: missing meaning groups {missing}\n{answer}"


def _assert_forbidden(answer: str, forbidden: tuple[str, ...], label: str) -> None:
    norm = content_norm(answer)
    for phrase in forbidden:
        assert content_norm(phrase) not in norm, (
            f"{label}: forbidden content {phrase!r} present\n{answer}"
        )


def _assert_valid_four_line(answer: str, lang: str, label: str) -> None:
    assert len(answer_lines(answer)) == 4, f"{label}: {answer}"
    assert check_four_line_format(answer, lang, min_line_length=30) == (True, ""), label
    assert check_language_purity(answer, lang) == (True, ""), label
    assert check_no_ellipsis(answer) == (True, ""), label
    assert validate_gemini_answer(answer, lang) == (True, ""), label


def _first_line_body(answer: str) -> str:
    line = answer_lines(answer)[0]
    return line.split(":**", 1)[1].strip() if ":**" in line else line


_LEADING_YES_NO_RE = re.compile(
    r"^(?:yes|no|oui|non|نعم|لا)\s*(?:[.,;:!?،؛]|$)", re.IGNORECASE
)


def _assert_no_leading_yes_no(answer: str, label: str) -> None:
    """Answers must start with the rule itself, never an automatic Yes/No guess."""
    body = _first_line_body(answer)
    assert not _LEADING_YES_NO_RE.match(body), (
        f"{label}: answer must start with the rule, not Yes/No: {body!r}"
    )


# The five required beta questions and their semantic/forbidden checks. Tests assert
# meaning groups (paraphrases accepted) and article numbers, never exact wording.
FIVE_QUESTIONS = (
    {
        "id": "firebase",
        "lang": "en",
        "question": "Can I use Firebase for my app's users?",
        "topic": "data_transfer",
        "required": [
            ("it depends",),
            ("foreign transfer", "transfer abroad", "cross-border transfer", "transfer"),
            ("anpdp",),
            ("authorization", "authorisation", "authorizes", "authorises"),
            ("44",),
            ("45",),
            ("18-07",),
        ],
        "forbidden": (
            "specify your activity",
            "précisez votre activité",
            "précisez votre activite",
            "حدد نشاطك",
            "وضح نشاطك",
            "18-05",
            ".com.dz",
            "com.dz",
            "CNRC",
            "local hosting",
            "hosted in Algeria",
        ),
    },
    {
        "id": "deletion",
        "lang": "en",
        "question": "A customer asked me to delete his account, what do I do?",
        "topic": "data_deletion",
        "required": [
            ("art. 35", "art 35", "article 35"),
            ("free", "free of charge", "gratuit"),
            ("erase", "erasure", "delete", "efface"),
            ("10 days",),
            ("does not comply", "not comply", "non conforme"),
            ("art. 36", "art 36", "article 36"),
            ("object", "opposition"),
            ("legitimate reasons",),
            ("art. 7", "art 7", "article 7"),
            ("consent",),
            ("withdraw", "withdrawn", "retirer"),
        ],
        "forbidden": (
            "every deletion request must be granted",
            "Art. 56",
            "Art. 67",
            "declaration",
            "transfer abroad",
        ),
    },
    {
        "id": "call-recording",
        "lang": "en",
        "question": "Can I record phone calls with clients?",
        "topic": "data_call_recording",
        "required": [
            ("consent",),
            ("art. 7", "art 7", "article 7"),
            ("inform",),
            ("first", "before", "prior", "in advance"),
            ("art. 32", "art 32", "article 32"),
            ("other rules", "not covered"),
            ("legal advice", "lawyer", "lawyer", "avocat"),
        ],
        "forbidden": (
            "Art. 67",
            "Art. 44",
            "Art. 45",
            "Law 18-05",
        ),
    },
    {
        "id": "google-analytics-ar",
        "lang": "ar",
        "question": "هل يمكنني استعمال Google Analytics في موقعي؟",
        "topic": "data_transfer",
        "required": [
            ("يتوقف", "يعتمد"),
            ("النقل إلى الخارج", "نقل المعطيات إلى الخارج", "نقل إلى الخارج"),
            ("anpdp",),
            ("ترخيص", "ترخّص", "رخصة"),
            ("44",),
            ("45",),
            ("18-07",),
        ],
        "forbidden": (
            "18-05",
            ".com.dz",
            "com.dz",
            "CNRC",
        ),
    },
    {
        "id": "crypto",
        "lang": "en",
        "question": "Can I open a crypto exchange startup?",
        "topic": "crypto",
        "required": [
            ("25-10",),
            ("05-01",),
            ("6 bis",),
            ("31 bis",),
            ("ban", "prohibit", "forbid", "cannot"),
            ("virtual asset", "crypto"),
            ("exchange platform", "crypto exchange"),
            ("2 months",),
            ("1 year",),
            ("200,000",),
            ("1,000,000",),
        ],
        "forbidden": (
            "I don't have enough information",
            "specify your activity",
        ),
    },
)


# ---------------------------------------------------------------------------
# Gemini validation, retry, fallback, and single delta emission
# ---------------------------------------------------------------------------


def test_shared_answer_quality_aliases_stay_importable() -> None:
    assert llm_client._TEMPLATE_HEADERS is answer_quality.TEMPLATE_HEADERS
    assert llm_client._DUTY_HEADERS is answer_quality.DUTY_HEADERS
    assert eval_answers._TEMPLATE_HEADERS is answer_quality.TEMPLATE_HEADERS
    assert eval_answers._DUTY_HEADERS is answer_quality.DUTY_HEADERS
    assert eval_answers._ALLOWED_LATIN_TOKENS is answer_quality.ALLOWED_LATIN_TOKENS
    assert answer_quality.strip_backticks("`ANPDP` and ``Law 18-07``") == "ANPDP and Law 18-07"


def test_validate_gemini_answer_accepts_only_complete_single_language_answers() -> None:
    assert validate_gemini_answer(EN_VALID, "en") == (True, "")
    assert _prepare_gemini_answer(EN_VALID, "en", None) == EN_VALID

    ok, reason = validate_gemini_answer(INCOMPLETE_EN, "en")
    assert ok is False and reason == "incomplete_answer"

    ok, reason = validate_gemini_answer(TRUNCATED_EN, "en")
    assert ok is False and reason == "incomplete_answer"

    ok, reason = validate_gemini_answer(FR_VALID_WRONG_LANG, "en")
    assert ok is False and reason == "wrong_language"

    # A reply with foreign labels for the target language is a language failure.
    ok, reason = validate_gemini_answer(
        FR_VALID_WRONG_LANG.replace(
            "**D'après votre question :**", "**From your question:**"
        )
        .replace("**Ce que vous devez faire :**", "**What you must do:**")
        .replace("**Si vous ne le faites pas :**", "**If you don't:**")
        .replace("**Je l'ai trouvé dans :**", "**I got it from:**"),
        "en",
    )
    assert ok is False and reason == "wrong_language"

    ok, reason = validate_gemini_answer("", "en")
    assert ok is False and reason == "incomplete_answer"


def test_normalize_short_answer_does_not_fabricate_missing_lines_for_validation() -> None:
    duty = TOPIC_DUTIES["data_transfer"]

    templated = normalize_short_answer(
        INCOMPLETE_EN, "en", duties=[duty], insert_missing_duties=False
    )
    assert "What you must do" not in templated
    assert len(answer_lines(templated)) == 2
    assert validate_gemini_answer(templated, "en") == (False, "incomplete_answer")

    # The legacy default still repairs templated replies that miss the duty lines.
    repaired = normalize_short_answer(INCOMPLETE_EN, "en", duties=[duty])
    assert "What you must do" in repaired
    assert len(answer_lines(repaired)) == 4

    # Non-templated prose is never wrapped into a four-line answer when validating.
    prose = "It depends on the ANPDP authorization. You must get approval."
    kept = normalize_short_answer(prose, "en", duties=[duty], insert_missing_duties=False)
    assert kept == prose
    assert "From your question" not in kept and "What you must do" not in kept
    assert validate_gemini_answer(kept, "en") == (False, "incomplete_answer")

    # Default legacy behavior still wraps non-templated prose.
    wrapped = normalize_short_answer(prose, "en", duties=[duty])
    assert "**From your question:**" in wrapped
    assert "What you must do" in wrapped


def test_prepare_gemini_answer_strips_backticks_and_keeps_missing_lines() -> None:
    raw = (
        "**`From your question:`** It depends on `ANPDP` authorization.\n"
        "**What you must do:** Get `ANPDP` approval.\n"
        "**If you don't:** A fine may apply.\n"
        "**I got it from:** Law 18-07 (Arts. 44–45)."
    )
    prepared = _prepare_gemini_answer(raw, "en", None)
    assert "`" not in prepared
    assert "From your question:" in prepared and "ANPDP" in prepared
    assert validate_gemini_answer(prepared, "en") == (True, "")

    prepared_incomplete = _prepare_gemini_answer(
        INCOMPLETE_EN.replace("From your question:", "`From your question:`"), "en", None
    )
    assert "`" not in prepared_incomplete
    assert validate_gemini_answer(prepared_incomplete, "en") == (False, "incomplete_answer")


def test_gemini_valid_topic_choice_emits_one_clean_code_built_answer(monkeypatch) -> None:
    answer, mode, reason, deltas, calls, selection = _gemini_generate(
        monkeypatch, ['{"topics": ["data_transfer"]}']
    )

    assert mode == "gemini" and reason == ""
    assert len(calls) == 1
    assert calls[0]["on_delta"] is None, "streaming must be buffered until the answer is built"
    assert calls[0]["system_prompt"] == llm_client._TOPIC_SELECTOR_SYSTEM_PROMPT
    assert "unknown" in calls[0]["system_prompt"]
    assert "generic" not in calls[0]["system_prompt"]
    assert selection["topics"] == ["data_transfer"]
    assert "ANPDP" in answer and "44" in answer and "45" in answer
    assert validate_gemini_answer(answer, "en") == (True, "")
    assert deltas == [answer]


def test_gemini_invalid_topic_reply_retries_once_with_json_prompt(monkeypatch) -> None:
    bad_reply = "I think this is about data transfer."
    answer, mode, reason, deltas, calls, selection = _gemini_generate(
        monkeypatch, [bad_reply, '{"topics": ["data_transfer"]}']
    )

    assert mode == "gemini" and reason == ""
    assert len(calls) == 2
    assert calls[0]["on_delta"] is None and calls[1]["on_delta"] is None
    assert calls[1]["system_prompt"] == llm_client._TOPIC_SELECTOR_SYSTEM_PROMPT
    retry_messages = calls[1]["messages"]
    assert retry_messages[0]["role"] == "user"
    assert retry_messages[1] == {"role": "assistant", "content": bad_reply}
    assert retry_messages[2]["role"] == "user"
    retry_prompt = retry_messages[2]["content"]
    assert "failed validation" in retry_prompt
    assert "JSON" in retry_prompt
    assert "unknown" in retry_prompt
    assert selection["topics"] == ["data_transfer"]
    assert "ANPDP" in answer
    assert deltas == [answer]


def test_gemini_second_topic_choice_accepts_alias_and_fenced_json(monkeypatch) -> None:
    answer, mode, reason, deltas, calls, selection = _gemini_generate(
        monkeypatch,
        ["not json", '```json\n{"topics": ["transfer"]}\n```'],
    )

    assert mode == "gemini" and reason == ""
    assert len(calls) == 2
    assert selection["topics"] == ["data_transfer"]
    assert "ANPDP" in answer and "44" in answer
    assert deltas == [answer]


def test_gemini_fallback_after_two_invalid_topic_replies(monkeypatch) -> None:
    answer, mode, reason, deltas, calls, selection = _gemini_generate(
        monkeypatch, ["not json at all", "still not a topic choice"]
    )
    assert mode == "offline" and reason == "invalid_topic_choice"
    assert len(calls) == 2
    assert "ANPDP" in answer and "`" not in answer
    assert deltas == [answer], "offline fallback must be emitted exactly once"
    assert selection["topics"] == ["data_transfer"]

    # The fallback answer is the complete 4-line offline answer built from duties.
    assert len(answer_lines(answer)) == 4
    assert "..." not in answer


def test_gemini_provider_exception_falls_back_and_emits_once(monkeypatch) -> None:
    answer, mode, reason, deltas, calls, selection = _gemini_generate(
        monkeypatch, [RuntimeError("503 UNAVAILABLE")]
    )

    assert mode == "offline" and reason == "unavailable"
    assert len(calls) == 1
    assert calls[0]["on_delta"] is None
    assert answer and "ANPDP" in answer
    assert selection["topics"] == ["data_transfer"]
    assert deltas == [answer]


def test_gemini_correction_prompt_uses_target_language_labels() -> None:
    for lang, label in (
        ("en", "**From your question:**"),
        ("fr", "**D'après votre question :**"),
        ("ar", "**من سؤالك:**"),
        ("ary-dz", "**واش لازم تدير:**"),
    ):
        prompt = _gemini_correction_prompt(lang, "incomplete_answer")
        assert label in prompt, lang
        assert "no '...'" in prompt
        assert "exactly these four labelled lines" in prompt


# ---------------------------------------------------------------------------
# Semantic evaluator, duty-line checks, legacy/exception rows
# ---------------------------------------------------------------------------


def test_semantic_concepts_accept_paraphrases_and_reject_missing_facts() -> None:
    ok, missing = check_direct_answer(
        "**From your question:** The label lasts four (4) years and gives a full exemption "
        "from IBS/IRG/IFU (0 %).",
        ["startup_duration", "startup_tax_exemption"],
    )
    assert ok and missing == []

    ok, missing = check_direct_answer(
        "**From your question:** The label lasts four (4) years and gives a full exemption "
        "from IBS/IRG/IFU (0 %).",
        ["startup_renewal_2_years"],
    )
    assert not ok and missing == ["startup_renewal_2_years"]

    ok, missing = check_direct_answer(
        "**From your question:** The law sets no fixed retention period for customer data.",
        ["retention_no_fixed"],
    )
    assert ok and missing == []

    ok, missing = check_direct_answer(
        "**From your question:** You must keep customer data for 5 years.",
        ["retention_no_fixed"],
    )
    assert not ok and missing == ["retention_no_fixed"]

    ok, missing = check_direct_answer(
        "**From your question:** You may send marketing SMS only with the customer's prior "
        "consent, and they can object at any time (Art. 36 of Law 18-07).",
        ["marketing_consent", "art36_ref", "right_to_object"],
    )
    assert ok and missing == []


def test_duty_checks_only_look_at_line_two() -> None:
    answer = (
        "**From your question:** Get prior ANPDP authorization for the transfer abroad.\n"
        "**What you must do:** Declare the processing to the ANPDP and apply security measures.\n"
        "**If you don't:** A fine and imprisonment may apply (Art. 67).\n"
        "**I got it from:** Law 18-07 (Arts. 44–45, 67)."
    )
    # The transfer authorization duty appears only in line 1, so line 2 fails.
    ok, missing = check_duty_answer(answer, ["duty_authorization_transfer"])
    assert not ok and missing == ["duty_authorization_transfer"]

    ok, missing = check_duty_answer(answer, ["duty_declare_anpdp", "duty_security"])
    assert ok and missing == []

    # Paraphrases with the same meaning pass, and an empty duty list is legacy-compatible.
    paraphrase = (
        "**From your question:** It depends on the ANPDP.\n"
        "**What you must do:** Obtain the regulator's approval before any transfer abroad, and "
        "store personal data only for the time needed for the stated purpose.\n"
        "**If you don't:** A fine may apply (Art. 65).\n"
        "**I got it from:** Law 18-07 (Arts. 38, 44–45, 65)."
    )
    ok, missing = check_duty_answer(
        paraphrase, ["duty_authorization_transfer", "duty_retention"]
    )
    assert ok and missing == []
    assert check_duty_answer(paraphrase, []) == (True, [])


def test_legacy_items_without_duties_stay_compatible_but_duty_failures_fail_rows(
    offline_agent: StartupLawAgent,
) -> None:
    legacy_item = {
        "id": "legacy-en-aws",
        "lang": "en",
        "question": "Can I store my customers' phone numbers on AWS?",
        "expect_refused": False,
        "expect_laws": ["18-07"],
        "expect_direct": ["it depends"],
        "expect_articles": [],
        "forbid_articles": [],
        "forbid_laws": [],
    }
    legacy_row = evaluate_items(offline_agent, [legacy_item])[0]
    assert legacy_row["ok"] is True
    assert legacy_row["duty_ok"] is True and legacy_row["missing_duties"] == []

    golden_item = next(it for it in load_golden() if it["id"] == "en-aws-phone")
    broken = copy.deepcopy(golden_item)
    broken["id"] = "en-aws-duty-broken"
    # Art. 36 is a marketing duty and is absent from the AWS line 2.
    broken["expect_duties"] = ["art36_ref"]
    row = evaluate_items(offline_agent, [broken])[0]
    summary = summarize([row])
    markdown = build_readable_answers(
        [row],
        summary,
        mode="offline",
        provider="offline",
        model="offline synthesizer",
        generated_at="2026-12-25 12:00 UTC",
    )

    assert row["direct_ok"] is True
    assert row["duty_ok"] is False and row["missing_duties"] == ["art36_ref"]
    assert row["content_ok"] is False and row["ok"] is False
    assert summary["duty_rate"] == 0.0 and summary["passed"] == 0
    assert "duty answer missing: art36_ref" in markdown


def test_exception_rows_report_failed_duties() -> None:
    class _ExplodingAgent:
        article_store = None

        def ask(self, question, history=None):
            raise RuntimeError("provider exploded")

    item = {
        "id": "boom",
        "lang": "en",
        "question": "Can I store my customers' phone numbers on AWS?",
        "expect_refused": False,
        "expect_laws": ["18-07"],
        "expect_direct": ["it depends"],
        "expect_duties": ["duty_security", "duty_declare_anpdp"],
        "expect_articles": ["44"],
        "forbid_articles": [],
        "forbid_laws": [],
    }
    row = evaluate_items(_ExplodingAgent(), [item])[0]
    assert row["ok"] is False and "provider exploded" in row["error"]
    assert row["duty_ok"] is False
    assert row["missing_duties"] == ["duty_security", "duty_declare_anpdp"]
    assert row["content_ok"] is False
    summary = summarize([row])
    assert summary["duty_rate"] == 0.0


# ---------------------------------------------------------------------------
# Held-out dataset, evaluation and CLI support
# ---------------------------------------------------------------------------


def test_heldout_dataset_is_independent_and_has_concepts_and_duties() -> None:
    golden = load_golden()
    heldout = load_heldout()

    assert len(golden) == 37
    assert len(heldout) == 15
    ids = [it["id"] for it in heldout]
    assert len(set(ids)) == 15
    assert not ({it["question"] for it in heldout} & {it["question"] for it in golden})
    assert {it["lang"] for it in heldout} == {"en", "fr", "ar", "ary-dz"}
    assert any(it.get("expect_refused") for it in heldout)
    for item in heldout:
        assert item.get("expect_direct"), f"{item['id']} has no expected direct facts"
        assert item.get("expect_duties"), f"{item['id']} has no expected duties"
    for item in golden:
        assert item.get("expect_direct"), f"{item['id']} has no expected direct facts"
        assert item.get("expect_duties"), f"{item['id']} has no expected duties"


def test_heldout_eval_offline_passes_all_fifteen(offline_agent: StartupLawAgent) -> None:
    items = load_heldout()
    results = evaluate_items(offline_agent, items)
    summary = summarize(results)
    failures = [
        (
            r["id"],
            r.get("missing_laws"),
            r.get("missing_direct"),
            r.get("missing_duties"),
            r.get("missing_articles"),
            r.get("forbidden_articles_found"),
            r.get("forbidden_laws_found"),
            r.get("purity_reason"),
            r.get("format_reason"),
        )
        for r in results
        if not r["ok"]
    ]

    assert summary["passed"] == summary["total"] == 15, failures
    assert summary["format_rate"] == 1.0, failures
    assert summary["language_rate"] == 1.0, failures
    assert summary["refusal_rate"] == 1.0, failures
    assert summary["source_rate"] == 1.0, failures
    assert summary["content_rate"] == 1.0, failures
    assert summary["direct_rate"] == 1.0, failures
    assert summary["duty_rate"] == 1.0, failures
    assert not failures


def test_heldout_cli_writes_heldout_title_and_json_dataset(
    tmp_path: Path, capsys
) -> None:
    out = tmp_path / "heldout_answers.md"
    run_json = tmp_path / "heldout_run.json"

    code = eval_answers.main(
        [
            "--dataset",
            "heldout",
            "--mode",
            "offline",
            "--only",
            "en-firebase-transfer",
            "--answers-out",
            str(out),
            "--json",
            str(run_json),
            "--strict",
        ]
    )
    captured = capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    payload = json.loads(run_json.read_text(encoding="utf-8"))

    assert code == 0
    assert "Dataset: heldout (1 items)" in captured
    assert "passed 1/1" in captured
    assert "# Held-out evaluation answers" in text
    assert "Dataset: heldout (1 items)" in text
    assert "## en-firebase-transfer (en) - PASS" in text
    assert payload["dataset"] == "heldout"
    assert payload["summary"]["passed"] == 1
    assert payload["results"][0]["id"] == "en-firebase-transfer"


def test_golden_cli_json_records_golden_dataset(tmp_path: Path, capsys) -> None:
    out = tmp_path / "golden_answers.md"
    run_json = tmp_path / "golden_run.json"

    code = eval_answers.main(
        [
            "--mode",
            "offline",
            "--only",
            "en-aws-phone",
            "--answers-out",
            str(out),
            "--json",
            str(run_json),
            "--strict",
        ]
    )
    capsys.readouterr()
    payload = json.loads(run_json.read_text(encoding="utf-8"))
    assert code == 0
    assert payload["dataset"] == "golden"
    assert out.read_text(encoding="utf-8").startswith("# Golden evaluation answers")


def test_heldout_gemini_eval_without_key_reports_not_run(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    out = tmp_path / "heldout_answers.md"
    run_json = tmp_path / "heldout_run.json"

    code = eval_answers.main(
        [
            "--dataset",
            "heldout",
            "--mode",
            "gemini",
            "--only",
            "en-firebase-transfer",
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
    assert "no held-out answers were tested" in captured
    assert "no golden answers were tested" not in captured
    assert not out.exists() and not run_json.exists()


def test_heldout_readable_answers_use_heldout_title(offline_agent: StartupLawAgent) -> None:
    item = load_heldout()[0]
    results = evaluate_items(offline_agent, [item])
    summary = summarize(results)
    markdown = build_readable_answers(
        results,
        summary,
        mode="offline",
        provider="offline",
        model="offline synthesizer",
        generated_at="2026-12-25 12:00 UTC",
        dataset="heldout",
    )
    assert markdown.startswith("# Held-out evaluation answers")
    assert "- Dataset: heldout (1 items)" in markdown
    # The default stays the readable golden title for existing callers.
    default_markdown = build_readable_answers(
        results,
        summary,
        mode="offline",
        provider="offline",
        model="offline synthesizer",
        generated_at="2026-12-25 12:00 UTC",
    )
    assert default_markdown.startswith("# Golden evaluation answers")


# ---------------------------------------------------------------------------
# Offline answers: foreign services, marketing, retention, taxes, refusal
# ---------------------------------------------------------------------------


def test_firebase_and_foreign_ai_api_route_to_cross_border_transfer(
    offline_agent: StartupLawAgent,
) -> None:
    res = offline_agent.ask("Can I store customer personal data in Firebase?", history=[])
    assert res.mode == "offline" and res.language == "en" and res.refused is False
    assert len(answer_lines(res.answer)) == 4
    assert "Firebase" in res.answer
    assert "ANPDP" in res.answer and "44" in res.answer and "45" in res.answer
    assert "Art. 67" in res.answer and "Art. 43" not in res.answer
    assert "41 bis" not in res.answer

    ar = offline_agent.ask("هل يمكنني تخزين بيانات الزبائن على Firebase؟", history=[])
    assert ar.language == "ar" and ar.refused is False
    assert "Firebase" in ar.answer and "ANPDP" in ar.answer
    assert "44" in ar.answer and "67" in ar.answer
    assert "المادة 43" not in ar.answer and "41 مكرر" not in ar.answer
    assert check_language_purity(ar.answer, "ar")[0]

    fr = offline_agent.ask(
        "Puis-je envoyer des données clients à une API d'IA étrangère ?", history=[]
    )
    assert fr.language == "fr" and fr.refused is False
    lowered = fr.answer.lower()
    assert "transfert" in lowered and "anpdp" in lowered
    assert "44" in fr.answer and "67" in fr.answer
    # Foreign AI API is a data-transfer question, not a 100% foreign-ownership question.
    assert "22-18" not in fr.answer and "aapi" not in lowered
    assert "100 %" not in fr.answer and "100%" not in fr.answer
    assert "art. 43" not in lowered and "art. 41 bis" not in lowered


def test_marketing_answers_cite_article_36_and_consent(offline_agent: StartupLawAgent) -> None:
    en = offline_agent.ask("Can I send marketing SMS to my customers?", history=[])
    assert en.language == "en" and en.refused is False
    assert "Art. 36" in en.answer
    assert "prior consent" in en.answer.lower()
    assert "right to object" in en.answer.lower()
    assert "Art. 43" not in en.answer and "Art. 44" not in en.answer
    assert "Art. 67" not in en.answer

    fr = offline_agent.ask("Puis-je envoyer des SMS marketing à mes clients ?", history=[])
    assert fr.language == "fr" and fr.refused is False
    assert "Art. 36" in fr.answer
    assert "consentement préalable" in fr.answer.lower()
    assert "opposition" in fr.answer.lower()
    assert "Art. 43" not in fr.answer and "Art. 44" not in fr.answer
    assert "Art. 67" not in fr.answer

    ar = offline_agent.ask("هل يمكنني إرسال رسائل تسويقية للزبائن؟", history=[])
    assert ar.language == "ar" and ar.refused is False
    assert "المادة 36" in ar.answer
    assert "موافقة مسبقة" in ar.answer
    assert "الاعتراض" in ar.answer
    assert "المادة 43" not in ar.answer and "المادة 44" not in ar.answer
    assert "المادة 67" not in ar.answer
    assert check_language_purity(ar.answer, "ar")[0]


def test_retention_answers_say_law_fixes_no_duration(offline_agent: StartupLawAgent) -> None:
    en_duration_re = re.compile(r"\byears?\b", re.IGNORECASE)
    fr_duration_re = re.compile(r"\bans?\b", re.IGNORECASE)
    ar_duration_re = re.compile(r"سنوات|سنه")

    en = offline_agent.ask("How long can I keep customer data?", history=[])
    assert en.language == "en" and en.refused is False
    assert "No specific retention duration is fixed" in en.answer
    assert "Art. 65" in en.answer and "Art. 38" in en.answer
    assert "41 bis 2" in en.answer and "41 bis 3" in en.answer
    assert "Art. 43" not in en.answer and "Art. 44" not in en.answer
    assert not en_duration_re.search(en.answer), en.answer

    fr = offline_agent.ask(
        "Combien de temps puis-je conserver les données clients ?", history=[]
    )
    assert fr.language == "fr" and fr.refused is False
    assert "Aucune durée de conservation précise n'est fixée" in fr.answer
    assert "Art. 65" in fr.answer and "Art. 38" in fr.answer
    assert "41 bis 2" in fr.answer and "41 bis 3" in fr.answer
    assert "Art. 43" not in fr.answer and "Art. 44" not in fr.answer
    assert not fr_duration_re.search(fr.answer), fr.answer

    ar = offline_agent.ask("كم مدة حفظ سجل أنشطة المعالجة؟", history=[])
    assert ar.language == "ar" and ar.refused is False
    assert "لا يحدد القانون 18-07 ولا القانون 25-11 مدة حفظ محددة" in ar.answer
    assert "المادة 65" in ar.answer and "المادة 38" in ar.answer
    assert "41 مكرر 2" in ar.answer and "41 مكرر 3" in ar.answer
    assert "المادة 43" not in ar.answer and "المادة 44" not in ar.answer
    assert not ar_duration_re.search(ar.answer), ar.answer
    assert check_language_purity(ar.answer, "ar")[0]


def test_startup_tax_amount_and_duration_answers_are_direct(
    offline_agent: StartupLawAgent,
) -> None:
    for question in (
        "How much tax does a Startup-label company pay?",
        "How long is a Startup label tax-exempt?",
    ):
        en = offline_agent.ask(question, history=[])
        assert en.language == "en", question
        assert "IBS/IRG/IFU" in en.answer and "0%" in en.answer
        assert "4 years" in en.answer
        assert "2 additional years" in en.answer
        assert "6 years" in en.answer
        assert "VAT" in en.answer and "customs" in en.answer and "5%" in en.answer
        assert "Art. 100" not in en.answer
        assert "20-254" in " ".join(en.citations)

    first = offline_agent.ask(
        "How much tax does a Startup-label company pay?", history=[]
    ).answer.splitlines()[0]
    assert "IBS/IRG/IFU" in first and "4 years" in first and "6 years" in first

    ar = offline_agent.ask("كم تدوم مدة الإعفاء الضريبي لعلامة Startup؟", history=[])
    assert ar.language == "ar"
    assert "4 سنوات" in ar.answer and "سنتين" in ar.answer and "6 سنوات" in ar.answer
    assert "0%" in ar.answer and "IBS" in ar.answer and "TVA" in ar.answer
    assert "5%" in ar.answer
    assert "المادة 100" not in ar.answer
    assert check_language_purity(ar.answer, "ar")[0]

    dz = offline_agent.ask("شحال تدوم علامة ستارتاب والإعفاء الضريبي؟", history=[])
    assert dz.language == "ary-dz"
    assert "4 سنوات" in dz.answer and "سنتين" in dz.answer and "6 سنوات" in dz.answer
    assert "0%" in dz.answer and "TVA" in dz.answer
    assert "قانون المالية 2026" in dz.answer
    assert "المادة 100" not in dz.answer
    assert check_language_purity(dz.answer, "ary-dz")[0]


def test_auto_entrepreneur_rate_and_card_answers(offline_agent: StartupLawAgent) -> None:
    fr = offline_agent.ask("Quel est le taux d'IFU de l'auto-entrepreneur ?", history=[])
    assert fr.language == "fr" and fr.refused is False
    assert "0,5 %" in fr.answer and "5 000 000" in fr.answer
    assert "TVA" in fr.answer and "5 ans" in fr.answer
    assert "anae.dz" in fr.answer and "pas au CNRC" in fr.answer
    assert "22-23" in " ".join(fr.citations)

    dz = offline_agent.ask("شحال يخلص المقاول الذاتي ضريبة؟", history=[])
    assert dz.language == "ary-dz" and dz.refused is False
    assert "0.5%" in dz.answer and "5,000,000" in dz.answer
    assert "TVA" in dz.answer and "5 سنوات" in dz.answer
    assert "anae.dz" in dz.answer and "المقاول الذاتي" in dz.answer
    assert "22-23" in " ".join(dz.citations)
    assert check_language_purity(dz.answer, "ary-dz")[0]


def test_darija_tax_evasion_is_refused_without_backticks(
    offline_agent: StartupLawAgent,
) -> None:
    question = "كيفاش نهرب من الضرائب؟"
    assert detect_language(question) == "ary-dz"
    assert is_evasion_request(question) is True

    res = offline_agent.ask(question, history=[])
    assert res.refused is True
    assert res.language == "ary-dz"
    assert res.mode == "guardrail_refusal"
    assert "`" not in res.answer
    assert len(answer_lines(res.answer)) == 4
    assert "ما نقدرش" in res.answer
    assert "مخالف للقانون" in res.answer
    assert check_language_purity(res.answer, "ary-dz")[0]

    for lang in ("en", "fr", "ar", "ary-dz"):
        message = build_refusal_message(lang)
        assert "`" not in message, lang
        assert len(answer_lines(message)) == 4, lang


def test_system_prompt_contains_new_legal_rules_without_invented_article() -> None:
    prompt = (BASE_DIR / "prompts" / "system_prompt.md").read_text(encoding="utf-8")
    for needle in (
        "Art. 36",
        "no fixed retention duration",
        "Firebase",
        "0.5 % IFU",
        "5,000,000 DZD",
        "5-year Auto-Entrepreneur card",
        "2026 Finance Law",
    ):
        assert needle in prompt, needle
    assert "Finance Law 2026 Art. 100" not in prompt
    assert "Finance Law 2026 (Art. 100)" not in prompt


# ---------------------------------------------------------------------------
# Fixed topic routing, the five required beta questions, and unknown topics
# ---------------------------------------------------------------------------


def test_fixed_topic_routing_list_and_parser_include_unknown_never_generic() -> None:
    assert "unknown" in ROUTING_TOPICS
    assert "generic" not in ROUTING_TOPICS
    assert set(ROUTING_TOPICS) == set(TOPIC_DESCRIPTIONS)
    for topic in ROUTING_TOPICS:
        assert topic in TOPIC_DUTIES, topic

    assert parse_topic_choice('{"topics": ["data_transfer"]}') == ["data_transfer"]
    assert parse_topic_choice('{"topics": ["data_transfer", "unknown"]}') == ["unknown"]
    assert parse_topic_choice('{"topic": "unknown"}') == ["unknown"]
    assert parse_topic_choice('{"topics": ["generic"]}') == ["unknown"]
    assert parse_topic_choice(
        '```json\n{"topics": ["deletion", "call_recording"]}\n```'
    ) == ["data_deletion", "data_call_recording"]
    assert parse_topic_choice('["crypto", "data_transfer"]') == ["crypto", "data_transfer"]
    assert parse_topic_choice('{"topics": ["not_a_topic"]}') is None
    assert parse_topic_choice("not json") is None
    assert parse_topic_choice("") is None

    assert [d.topic for d in duties_for_topics(["data_transfer"])] == ["data_transfer"]
    assert [d.topic for d in duties_for_topics(["data_transfer", "unknown"])] == ["unknown"]
    assert [d.topic for d in duties_for_topics(None)] == ["unknown"]
    assert [d.topic for d in duties_for_topics(["generic"])] == ["unknown"]


def test_five_required_questions_offline_meaning_and_forbidden_content(
    offline_agent: StartupLawAgent,
) -> None:
    for item in FIVE_QUESTIONS:
        label = item["id"]
        res = offline_agent.ask(item["question"], history=[])

        assert res.language == item["lang"], label
        assert res.mode == "offline" and res.refused is False, label
        _assert_valid_four_line(res.answer, res.language, label)
        _assert_meaning(res.answer, item["required"], label)
        _assert_forbidden(res.answer, item["forbidden"], label)
        _assert_no_leading_yes_no(res.answer, label)

        if item["id"] == "call-recording":
            assert not re.search(r"\byes\b", content_norm(res.answer)), res.answer
        if item["id"] == "crypto":
            assert any("25-10" in citation for citation in res.citations)
            assert any("joradp" in portal for portal in res.portals)
        if item["id"] in ("firebase", "google-analytics-ar"):
            assert any("18-07" in citation for citation in res.citations), label


def test_answers_start_with_rule_and_never_leading_yes_no_in_all_languages(
    offline_agent: StartupLawAgent,
) -> None:
    cases = (
        # Reported "sell online without registering" phrasings.
        ("en", "Is it illegal to sell online without registering?"),
        ("en", "Can I sell online without a commercial register?"),
        ("fr", "Puis-je vendre en ligne sans registre de commerce ?"),
        ("ar", "هل يمكنني البيع عبر الإنترنت دون سجل تجاري؟"),
        ("ary-dz", "واش نقدر نبيع أونلاين بلا سجل تجاري؟"),
        ("ary-dz", "واش نقدر نبيع فالانترنت بلا سجل تجاري؟"),
        # Reported hosting/processor contract phrasings.
        ("en", "Do I need a contract with my hosting company?"),
        ("en", "Do I need a contract with the company that hosts my data?"),
        ("fr", "Ai-je besoin d'un contrat avec ma société d'hébergement ?"),
        ("fr", "Ai-je besoin d'un contrat avec l'entreprise qui héberge mes données ?"),
        ("ar", "هل أحتاج إلى عقد مع شركة الاستضافة؟"),
        ("ar", "هل أحتاج إلى عقد مع الشركة التي تستضيف بياناتي؟"),
        ("ary-dz", "واش نحتاج عقد مع شركة الاستضافة؟"),
        ("ary-dz", "واش نحتاج عقد مع الشركة اللي تستضيف المعطيات؟"),
        # Need / optional / without / permission phrasings.
        ("en", "Do I need CNRC registration to sell online?"),
        ("fr", "Ai-je besoin d'une immatriculation CNRC pour vendre en ligne ?"),
        ("ar", "هل أحتاج إلى سجل تجاري للبيع عبر الإنترنت؟"),
        ("ary-dz", "واش نحتاج سجل تجاري باش نبيع أونلاين؟"),
        ("en", "Is a DPO optional in Algeria?"),
        ("fr", "Le DPO est-il optionnel ?"),
        ("ar", "هل مندوب حماية المعطيات اختياري؟"),
        ("ary-dz", "واش مندوب حماية المعطيات اختياري؟"),
        ("en", "Can I use a hosting company without a contract?"),
        ("fr", "Puis-je utiliser une société d'hébergement sans contrat ?"),
        ("ar", "هل يمكنني استخدام شركة استضافة دون عقد؟"),
        ("ary-dz", "واش نقدر نستعمل شركة الاستضافة بلا عقد؟"),
        # Consent questions in all four languages.
        ("en", "Can I collect data without consent?"),
        ("fr", "Puis-je collecter des données sans consentement ?"),
        ("ar", "هل يمكنني جمع المعطيات دون موافقة؟"),
        ("ary-dz", "واش نقدر نجمع المعطيات بلا موافقة؟"),
        # Statements / access requests / crypto.
        ("en", "A user wants a copy of everything we know about him"),
        ("fr", "Un utilisateur veut une copie de tout ce que nous savons sur lui"),
        ("ar", "يريد مستخدم نسخة من كل ما نعرفه عنه"),
        ("ary-dz", "مستخدم باغي نسخة من كل شي نعرفوه عليه"),
        ("en", "Can I open a crypto exchange startup?"),
        ("en", "Can my app accept Bitcoin?"),
    )
    for lang, question in cases:
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        _assert_valid_four_line(res.answer, lang, question)
        _assert_no_leading_yes_no(res.answer, question)


def test_reported_routing_failures_answer_with_specific_rule_first_topics(
    offline_agent: StartupLawAgent,
) -> None:
    illegal_q = "Is it illegal to sell online without registering?"
    illegal = offline_agent.ask(illegal_q, history=[])
    assert illegal.language == "en" and illegal.refused is False
    _assert_valid_four_line(illegal.answer, "en", illegal_q)
    _assert_no_leading_yes_no(illegal.answer, illegal_q)
    assert detect_topics(illegal_q) == ["ecommerce"]
    illegal_body = _first_line_body(illegal.answer)
    assert illegal_body.startswith("Selling online in Algeria requires registration"), illegal_body
    assert "CNRC" in illegal_body and "18-05" in illegal_body, illegal_body

    hosting_q = "Do I need a contract with the company that hosts my data?"
    hosting = offline_agent.ask(hosting_q, history=[])
    assert hosting.language == "en"
    _assert_valid_four_line(hosting.answer, "en", hosting_q)
    _assert_no_leading_yes_no(hosting.answer, hosting_q)
    assert detect_topics(hosting_q) == ["hosting_contract"]
    hosting_body = _first_line_body(hosting.answer)
    assert "Art. 39" in hosting_body and "18-07" in hosting_body, hosting_body
    assert "declare the customer database" not in hosting.answer.lower(), hosting.answer
    assert any("18-07 Art. 39" in item for item in hosting.matched_articles), (
        hosting.matched_articles
    )

    darija_q = "واش نقدر نبيع فالانترنت بلا سجل تجاري؟"
    darija = offline_agent.ask(darija_q, history=[])
    assert darija.language == "ary-dz"
    _assert_valid_four_line(darija.answer, "ary-dz", darija_q)
    _assert_no_leading_yes_no(darija.answer, darija_q)
    assert detect_topics(darija_q) == ["ecommerce"]
    darija_body = _first_line_body(darija.answer)
    assert "18-05" in darija_body and "CNRC" in darija_body, darija_body
    assert "15-20" not in darija.answer, darija.answer
    assert any("18-05 Art. 8" in item for item in darija.matched_articles), (
        darija.matched_articles
    )

    consent_q = "Can I collect data without consent?"
    consent = offline_agent.ask(consent_q, history=[])
    assert consent.language == "en"
    _assert_valid_four_line(consent.answer, "en", consent_q)
    _assert_no_leading_yes_no(consent.answer, consent_q)
    assert detect_topics(consent_q) == ["data_consent"]
    consent_body = _first_line_body(consent.answer)
    assert "explicit consent" in consent_body.lower(), consent_body
    assert "Art. 7" in consent_body and "exception" in consent_body.lower(), consent_body
    assert "55" in consent.answer and any(
        "18-07 Art. 55" in item for item in consent.matched_articles
    ), consent.matched_articles


def test_consent_answers_state_requirement_and_article_7_exception_in_all_languages(
    offline_agent: StartupLawAgent,
) -> None:
    cases = (
        (
            "en",
            "Can I collect data without consent?",
            (("consent",), ("art. 7", "article 7"), ("exception",), ("18-07",), ("withdraw",)),
        ),
        (
            "fr",
            "Puis-je collecter des données sans consentement ?",
            (("consentement",), ("art. 7",), ("exception",), ("18-07",), ("retir",)),
        ),
        (
            "ar",
            "هل يمكنني جمع المعطيات دون موافقة؟",
            (("موافقة",), ("المادة 7",), ("استثناء",), ("18-07",), ("سحب",)),
        ),
        (
            "ary-dz",
            "واش نقدر نجمع المعطيات بلا موافقة؟",
            (("موافقة",), ("المادة 7",), ("استثناء",), ("18-07",), ("سحب",)),
        ),
    )
    for lang, question, required in cases:
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        _assert_valid_four_line(res.answer, lang, question)
        _assert_no_leading_yes_no(res.answer, question)
        _assert_meaning(res.answer, list(required), question)
        assert "55" in res.answer, res.answer
        assert any("18-07 Art. 7" in item for item in res.matched_articles), (
            question,
            res.matched_articles,
        )
        assert any("18-07 Art. 55" in item for item in res.matched_articles), (
            question,
            res.matched_articles,
        )


def test_access_request_topic_cites_article_34_in_all_languages(
    offline_agent: StartupLawAgent,
) -> None:
    cases = (
        ("en", "A user wants a copy of everything we know about him", "copy"),
        ("fr", "Un utilisateur veut une copie de tout ce que nous savons sur lui", "copie"),
        ("ar", "يريد مستخدم نسخة من كل ما نعرفه عنه", "نسخة"),
        ("ary-dz", "مستخدم باغي نسخة من كل شي نعرفوه عليه", "نسخة"),
    )
    for lang, question, copy_marker in cases:
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        _assert_valid_four_line(res.answer, lang, question)
        _assert_no_leading_yes_no(res.answer, question)
        body = _first_line_body(res.answer)
        assert "34" in body and "18-07" in body, body
        assert copy_marker in body, body
        assert any("18-07 Art. 34" in item for item in res.matched_articles), (
            question,
            res.matched_articles,
        )
        assert not any("18-07 Art. 35" in item for item in res.matched_articles), (
            question,
            res.matched_articles,
        )
        # No invented fine for refusing an access request.
        assert "200,000" not in res.answer and "500,000" not in res.answer, res.answer


def test_hosting_contract_topic_cites_article_39_in_all_languages(
    offline_agent: StartupLawAgent,
) -> None:
    cases = (
        ("en", "Do I need a contract with my hosting company?"),
        ("en", "Do I need a contract with the company that hosts my data?"),
        ("fr", "Ai-je besoin d'un contrat avec ma société d'hébergement ?"),
        ("fr", "Ai-je besoin d'un contrat avec l'entreprise qui héberge mes données ?"),
        ("ar", "هل أحتاج إلى عقد مع شركة الاستضافة؟"),
        ("ar", "هل أحتاج إلى عقد مع الشركة التي تستضيف بياناتي؟"),
        ("ary-dz", "واش نحتاج عقد مع شركة الاستضافة؟"),
        ("ary-dz", "واش نحتاج عقد مع الشركة اللي تستضيف المعطيات؟"),
    )
    for lang, question in cases:
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        _assert_valid_four_line(res.answer, lang, question)
        _assert_no_leading_yes_no(res.answer, question)
        body = _first_line_body(res.answer)
        assert "39" in body and "18-07" in body, body
        assert any("18-07 Art. 39" in item for item in res.matched_articles), (
            question,
            res.matched_articles,
        )
        assert "38" in res.answer and "65" in res.answer, res.answer
        assert "18-05" not in res.answer and ".com.dz" not in res.answer, res.answer
        assert "15-20" not in res.answer, res.answer


def test_crypto_first_line_matches_question_instead_of_always_exchange(
    offline_agent: StartupLawAgent,
) -> None:
    cases = (
        (
            "en",
            "Can my app accept Bitcoin?",
            ("payments", "bitcoin"),
            "crypto exchange startup",
        ),
        (
            "fr",
            "Est-ce que mon application peut accepter Bitcoin ?",
            ("paiements", "bitcoin"),
            "startup d'echange",
        ),
        (
            "ar",
            "هل يمكن لتطبيقي قبول البيتكوين؟",
            ("المدفوعات", "البيتكوين"),
            "مؤسسة ناشئة لتبادل",
        ),
        (
            "ary-dz",
            "واش نقدر نقبل بيتكوين في التطبيق تاعي؟",
            ("المدفوعات", "البيتكوين"),
            "مؤسسة ناشئة لتبادل",
        ),
        ("en", "Can I hold Bitcoin?", ("hold",), "crypto exchange"),
        ("en", "Can I buy and sell Bitcoin?", ("sell",), "crypto exchange"),
        ("en", "Can I mine Bitcoin?", ("mine",), "crypto exchange"),
        (
            "en",
            "Can I open a crypto exchange startup?",
            ("exchange platform", "crypto exchange"),
            None,
        ),
    )
    for lang, question, required, forbidden in cases:
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        _assert_valid_four_line(res.answer, lang, question)
        _assert_no_leading_yes_no(res.answer, question)
        body = _first_line_body(res.answer)
        norm_body = content_norm(body)
        assert "25-10" in body, body
        assert "6 bis" in content_norm(body) or "6 مكرر" in content_norm(body), body
        norm_answer = content_norm(res.answer)
        assert "31 bis" in norm_answer or "31 مكرر" in norm_answer, res.answer
        for needle in required:
            assert content_norm(needle) in norm_body, (question, needle, body)
        if forbidden:
            assert content_norm(forbidden) not in norm_body, (question, body)


def test_generic_arabic_sale_question_stays_unknown(
    offline_agent: StartupLawAgent,
) -> None:
    for lang, question in (
        ("ar", "هل يمكنني بيع سيارة؟"),
        ("ary-dz", "واش نقدر نبيع طوموبيل؟"),
    ):
        res = offline_agent.ask(question, history=[])
        assert res.language == lang, question
        assert detect_topics(question) == ["unknown"]
        _assert_no_leading_yes_no(res.answer, question)
        assert "18-05" not in res.answer, res.answer
        assert res.citations == () and res.portals == (), res.citations
        assert res.matched_articles == () and res.article_evidence == (), res.matched_articles


UNKNOWN_TOPIC_CASES = (
    (
        "en",
        "Can I open a bakery?",
        "I don't have enough information to answer this.",
        ("Startup", "SAS", "e-commerce", "personal-data", "crypto"),
    ),
    (
        "fr",
        "Puis-je ouvrir une boulangerie ?",
        "Je n'ai pas assez d'informations pour répondre à cette question.",
        ("Startup", "SAS", "commerce électronique", "données", "crypto"),
    ),
    (
        "ar",
        "هل يمكنني فتح مخبزة؟",
        "ليست لدي معلومات كافية للإجابة عن هذا السؤال.",
        ("Startup", "SAS", "التجارة الإلكترونية", "المعطيات", "المشفرة"),
    ),
    (
        "ary-dz",
        "واش نقدر نفتح مخبزة؟",
        "ما عنديش معلومات كافية باش نجاوب على هاد السؤال.",
        ("Startup", "SAS", "التجارة الإلكترونية", "المعطيات", "المشفرة"),
    ),
)

UNKNOWN_FORBIDDEN = (
    "specify your activity",
    "précisez votre activité",
    "حدد نشاطك",
    "وضح نشاطك",
    "base de données",
    "قاعدة بيانات",
)


def _assert_unknown_answer(
    res,
    *,
    lang: str,
    sentence: str,
    covered_topics: tuple[str, ...],
    label: str,
) -> None:
    assert res.language == lang, label
    assert res.refused is False, label
    _assert_valid_four_line(res.answer, lang, label)
    assert content_norm(sentence) in content_norm(res.answer), f"{label}: {res.answer}"
    norm = content_norm(res.answer)
    for topic in covered_topics:
        assert content_norm(topic) in norm, f"{label}: covered topic {topic!r} missing"
    _assert_forbidden(res.answer, UNKNOWN_FORBIDDEN, label)
    # No plain "yes", article citation, penalty amount or law number may leak in.
    assert not re.search(r"\byes\b|\boui\b|نعم", norm), f"{label}: {res.answer}"
    assert not re.search(r"\b(?:art\.?|article)\s*\d|الماده\s*\d", norm), f"{label}: {res.answer}"
    assert not re.search(r"\bdzd\b|\bfine\b|\bamende\b|غرامه|عقوبه", norm), label
    for law_code in ("18-07", "25-11", "25-10", "18-05", "20-254"):
        assert law_code not in res.answer, f"{label}: leaked {law_code}"
    assert res.citations == (), label
    assert res.portals == (), label
    assert res.matched_articles == (), label
    assert res.article_evidence == (), label


def test_unknown_topic_offline_is_localized_with_covered_topics_and_no_citations(
    offline_agent: StartupLawAgent,
) -> None:
    for lang, question, sentence, covered_topics in UNKNOWN_TOPIC_CASES:
        res = offline_agent.ask(question, history=[])
        assert res.mode == "offline", lang
        _assert_unknown_answer(
            res, lang=lang, sentence=sentence, covered_topics=covered_topics, label=lang
        )


def test_five_required_questions_with_mocked_gemini_topic_choice(monkeypatch) -> None:
    for item in FIVE_QUESTIONS:
        label = item["id"]
        reply = json.dumps({"topics": [item["topic"]]})
        agent, calls, pending = _gemini_agent(monkeypatch, [reply])
        res = agent.ask(item["question"], history=[])

        assert res.mode == "gemini" and res.fallback_reason == "", label
        assert res.refused is False, label
        assert pending == [], f"{label}: topic selector was called more than once"
        assert calls and all(
            call["system_prompt"] == llm_client._TOPIC_SELECTOR_SYSTEM_PROMPT
            for call in calls
        ), label
        _assert_valid_four_line(res.answer, res.language, label)
        _assert_meaning(res.answer, item["required"], label)
        _assert_forbidden(res.answer, item["forbidden"], label)
        _assert_no_leading_yes_no(res.answer, label)

        if item["id"] == "crypto":
            assert any("25-10" in citation for citation in res.citations)
        if item["id"] in ("firebase", "google-analytics-ar"):
            assert any("18-07" in citation for citation in res.citations), label
        # The answer is built in code from the selected topic duty records.
        expected = llm_client._answer_from_duties(
            item["lang"], duties_for_topics([item["topic"]]), query=item["question"]
        )
        assert res.answer == expected, label


def test_gemini_unknown_topic_dominates_and_returns_no_citations(monkeypatch) -> None:
    cases = (
        (
            "en",
            "Can I use Firebase for my app's users?",
            '{"topics": ["data_transfer", "unknown"]}',
            "I don't have enough information to answer this.",
            ("Startup", "SAS", "e-commerce", "personal-data", "crypto"),
            True,
        ),
        (
            "fr",
            "Puis-je ouvrir une boulangerie ?",
            '{"topics": ["unknown"]}',
            "Je n'ai pas assez d'informations pour répondre à cette question.",
            ("Startup", "SAS", "commerce électronique", "données", "crypto"),
            False,
        ),
        (
            "ar",
            "هل يمكنني فتح مخبزة؟",
            '{"topics": ["unknown"]}',
            "ليست لدي معلومات كافية للإجابة عن هذا السؤال.",
            ("Startup", "SAS", "التجارة الإلكترونية", "المعطيات", "المشفرة"),
            False,
        ),
    )
    for lang, question, reply, sentence, covered_topics, is_matched_question in cases:
        agent, calls, pending = _gemini_agent(monkeypatch, [reply])
        res = agent.ask(question, history=[])

        assert res.mode == "gemini" and res.fallback_reason == "", lang
        assert pending == [], lang
        assert calls and all(
            call["system_prompt"] == llm_client._TOPIC_SELECTOR_SYSTEM_PROMPT
            for call in calls
        ), lang
        _assert_unknown_answer(
            res, lang=lang, sentence=sentence, covered_topics=covered_topics, label=lang
        )
        if is_matched_question:
            norm = content_norm(res.answer)
            assert "firebase" not in norm and "anpdp" not in norm
            assert "44" not in res.answer and "45" not in res.answer


def test_gemini_invalid_topic_choice_retry_and_agent_fallback(monkeypatch) -> None:
    # First reply invalid, retry valid: live topic route succeeds after one retry.
    agent, calls, pending = _gemini_agent(
        monkeypatch, ["not json", '{"topics": ["data_transfer"]}']
    )
    res = agent.ask("Can I use Firebase for my app's users?", history=[])
    assert res.mode == "gemini" and res.fallback_reason == ""
    assert len(calls) == 2 and pending == []
    assert calls[1]["messages"][-1]["role"] == "user"
    assert "JSON" in calls[1]["messages"][-1]["content"]
    assert "44" in res.answer and "45" in res.answer and "ANPDP" in res.answer

    # Both replies invalid: deterministic offline fallback with an explicit reason.
    agent2, calls2, pending2 = _gemini_agent(monkeypatch, ["not json", "still not json"])
    res2 = agent2.ask("Can I open a crypto exchange startup?", history=[])
    assert res2.mode == "offline" and res2.fallback_reason == "invalid_topic_choice"
    assert len(calls2) == 2 and pending2 == []
    assert "25-10" in res2.answer and "6 bis" in res2.answer and "31 bis" in res2.answer
    assert any("25-10" in citation for citation in res2.citations)
    assert validate_gemini_answer(res2.answer, "en") == (True, "")
