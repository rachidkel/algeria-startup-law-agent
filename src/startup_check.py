"""Check my startup: bounded Gemini action loop + code-built legal checklist.

Flow
----
1. The user describes a business in plain language.
2. Code extracts only the facts that are clearly stated, then (when a Gemini key
   is configured) asks the model to choose ONE fixed-list action as strict JSON:
   ``ask_question(fact_id)``, ``lookup_topic(topic_id)``, ``build_checklist()``
   or ``out_of_scope()``.
3. Code validates and runs the action and returns the result to the model. The
   loop pauses whenever the model asks the user a question and resumes on the
   answer. It stops after ``build_checklist``, ``out_of_scope``, a refusal, or
   **8 model action steps**; model calls are capped per session.
4. Checklist items (what to do, why, risk, source) are ALWAYS built in code from
   the curated ``TOPIC_DUTIES`` / article records. The model never drafts a
   duty, penalty, article number or deadline and its text is never copied into
   a checklist item.

When no Gemini key is configured, the provider is not Gemini, or the model
fails / replies invalidly, the same state machine switches to a fixed
questionnaire that asks the needed unanswered questions and then builds the
checklist with the same code.

Descriptions, answers and model transcripts live only in the caller's
in-memory per-session state (``src/web.py``); nothing is written to disk or
logged.
"""

from __future__ import annotations

import json
from functools import lru_cache
from threading import Lock
from typing import Any

from . import llm_client
from . import startup_i18n as i18n
from .article_store import ArticleStore
from .config import ARTICLES_PATH, Settings
from .guardrails import build_refusal_message, detect_language, is_evasion_request
from .obligations import ROUTING_TOPIC_LABELS, TOPIC_DUTIES, Duty
from .startup_extract import (
    CHECKLIST_TOPICS,
    FACT_ORDER,
    FACTS,
    LOOKUP_TOPICS,
    MAX_DESCRIPTION_CHARS,
    MAX_MODEL_CALLS,
    MAX_STEPS,
    OPTION_KEYS,
    ActionError,
    extract_facts,
    normalize_answer,
    parse_action,
)

__all__ = [
    "MAX_STEPS",
    "MAX_MODEL_CALLS",
    "MAX_DESCRIPTION_CHARS",
    "FACT_ORDER",
    "FACTS",
    "CHECKLIST_TOPICS",
    "LOOKUP_TOPICS",
    "CheckError",
    "new_check_state",
    "start_check",
    "handle_check_answer",
    "build_checklist",
    "extract_facts",
    "normalize_answer",
    "parse_action",
]

MAX_ANSWER_CHARS = 4000
YES_DATA = {"contact", "account", "payment", "sensitive", "mixed"}


class CheckError(ValueError):
    """Invalid check request (mapped to HTTP 400 by the web layer)."""


# ---------------------------------------------------------------------------
# State and payload
# ---------------------------------------------------------------------------


def new_check_state(description: str, language: str | None = None) -> dict[str, Any]:
    """Create an empty in-memory checkup state for one browser session."""
    desc = (description or "").strip()
    lang = language if language in i18n.LANGS else detect_language(desc)
    if lang not in i18n.LANGS:
        lang = "en"
    return {
        "active": True,
        "stage": "collecting",
        "language": lang,
        "description": desc[:MAX_DESCRIPTION_CHARS],
        "facts": {fid: None for fid in FACT_ORDER},
        "skipped": [],
        "label_intent": False,
        "pending_fact": None,
        "confirm_fact": None,
        "steps_used": 0,
        "model_calls": 0,
        "invalid_replies": 0,
        "looked_up": [],
        "mode": "agent",
        "fallback": False,
        "fallback_reason": "",
        "history": [],
        "agent_messages": [],
        "checklist": None,
        "final": None,
        "refusal": "",
    }


def _ui_labels(lang: str) -> dict[str, str]:
    keys = (
        "title", "open", "close", "intro", "placeholder", "start", "privacy",
        "fallback_notice", "step_title", "question_progress", "answer_placeholder",
        "answer_send", "skip", "build_now", "restart", "checklist_facts",
        "section_applies", "section_may_apply", "section_not_covered",
        "what", "why", "risk", "source", "final_disclaimer",
    )
    labels = {key: i18n.text(lang, key) for key in keys}
    labels["not_legal_advice"] = i18n.beta_label(lang)
    return labels


def _record(state: dict[str, Any], steps: list[str], text: str) -> None:
    """Add one plain-language agent step to this turn and to the session history."""
    if not text:
        return
    steps.append(text)
    history = list(state.get("history") or [])
    history.append(text)
    state["history"] = history[-60:]


def _payload(state: dict[str, Any], steps: list[str]) -> dict[str, Any]:
    """Public JSON payload returned by the check endpoints (never raw state)."""
    lang = state["language"]
    final = state.get("final") or {}
    status = final.get("status") if final else "question"
    if status == "question" and not state.get("pending_fact"):
        # Defensive invariant: never return an empty question; build what we have.
        state["pending_fact"] = None
        _finish_checklist(state, [])
        final = state.get("final") or {}
        status = final.get("status")

    payload: dict[str, Any] = {
        "status": status,
        "language": lang,
        "mode": state["mode"],
        "fallback": bool(state["fallback"]),
        "fallback_reason": state["fallback_reason"],
        "steps": list(steps),
        "history": list(state.get("history") or []),
        "message": "",
        "question": None,
        "checklist": None,
        "refused": False,
        "not_legal_advice": i18n.beta_label(lang),
        "labels": _ui_labels(lang),
        "progress": {"steps_used": state["steps_used"], "max_steps": MAX_STEPS},
    }

    if status == "question":
        fid = state["pending_fact"]
        confirming = state.get("confirm_fact") == fid
        if confirming:
            payload["message"] = i18n.text(lang, "confirm_prompt")
        else:
            payload["message"] = i18n.text(lang, "question_preamble")
        payload["question"] = {
            "fact_id": fid,
            "text": i18n.question_text(lang, fid),
            "options": [
                {"key": key, "label": i18n.option_label(lang, fid, key)}
                for key in OPTION_KEYS[fid]
            ],
            "allow_free_text": True,
        }
        if confirming:
            payload["question"]["confirm"] = True
            payload["question"]["text"] = (
                i18n.text(lang, "confirm_prompt") + " " + payload["question"]["text"]
            )
    elif status == "checklist":
        checklist = state.get("checklist") or {}
        payload["checklist"] = checklist
        counts = checklist.get("counts") or {}
        payload["message"] = i18n.text(lang, "checklist_intro").format(
            applies=counts.get("applies", 0),
            maybe=counts.get("may_apply", 0),
            not_covered=counts.get("not_covered", 0),
        )
    elif status == "out_of_scope":
        payload["message"] = i18n.text(lang, "out_of_scope")
    elif status == "refused":
        payload["message"] = state.get("refusal") or build_refusal_message(lang)
        payload["refused"] = True
    return payload


def _ask_fact(
    state: dict[str, Any],
    fact_id: str,
    steps: list[str],
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    lang = state["language"]
    state["pending_fact"] = fact_id
    state["confirm_fact"] = fact_id if confirm else None
    key = "step_confirm" if confirm else "step_asking"
    _record(
        state,
        steps,
        i18n.text(lang, key).format(topic=i18n.fact_label(lang, fact_id)),
    )
    return _payload(state, steps)


# ---------------------------------------------------------------------------
# Model-facing prompt and bounded action loop
# ---------------------------------------------------------------------------


def _facts_for_prompt(state: dict[str, Any]) -> dict[str, Any]:
    lang = state["language"]
    out: dict[str, Any] = {}
    for fid in FACT_ORDER:
        value = state["facts"].get(fid)
        if fid in state["skipped"]:
            out[fid] = "skipped (unknown)"
        elif value is not None:
            out[fid] = f"{value} ({i18n.option_label(lang, fid, value)})"
        else:
            out[fid] = "unknown"
    return out


def _system_prompt() -> str:
    topics = "\n".join(f"- {tid}: {ROUTING_TOPIC_LABELS.get(tid, tid)}" for tid in LOOKUP_TOPICS)
    facts = "\n".join(f"- {fid}: {i18n.question_text('en', fid)}" for fid in FACT_ORDER)
    return (
        "You are the action planner for 'Check my startup' in an Algerian startup and data-law assistant.\n"
        "You NEVER write legal advice, duties, penalties, article numbers, deadlines or checklist text. "
        "A deterministic code builder turns curated legal records into the checklist. Your only job is to choose ONE action per turn.\n"
        "Reply with ONLY one strict JSON object (no markdown, no prose, no extra keys) in one of these exact shapes:\n"
        '{"action":"ask_question","fact_id":"<fact_id>"}\n'
        '{"action":"lookup_topic","topic_id":"<topic_id>"}\n'
        '{"action":"build_checklist"}\n'
        '{"action":"out_of_scope","reason":"<short reason>"}\n'
        "Rules:\n"
        "1. Ask ONE question at a time with ask_question, only for a fact listed below that is still unknown and not skipped. "
        "Never ask for a name, email, phone number or other contact details.\n"
        "2. Ask only facts you actually need. If a known fact already makes a question unnecessary, skip it.\n"
        "3. Use lookup_topic only with a topic_id from the fixed list below, when checking which rules may apply.\n"
        "4. Choose build_checklist as soon as you have enough facts to classify the checklist topics, or when the user asks to build it. "
        "Unanswered facts stay unknown and will be listed as 'may apply, ask a lawyer', never as 'no'.\n"
        "5. Choose out_of_scope only when the business is clearly outside Algerian startup, company, e-commerce, crypto and personal-data rules. "
        "Crypto/virtual-asset ideas ARE in scope: choose build_checklist (code handles the Law 25-10 ban).\n"
        f"6. The whole check stops after {MAX_STEPS} action steps; the code builds the checklist automatically at that limit.\n"
        f"Facts (fixed list):\n{facts}\n"
        f"Topics (fixed list):\n{topics}\n"
        "Example valid replies: {\"action\":\"ask_question\",\"fact_id\":\"collects_personal_data\"} or {\"action\":\"build_checklist\"}."
    )


def _initial_agent_content(state: dict[str, Any]) -> str:
    facts = {fid: v for fid, v in state["facts"].items() if v is not None}
    return (
        "The user described their business below. Facts already extracted by code are listed too.\n"
        f"Language: {state['language']}\n"
        f"Description:\n{state['description']}\n"
        f"Known facts: {json.dumps(facts, ensure_ascii=False)}\n"
        "Choose the next single action as strict JSON."
    )


def _append_agent(state: dict[str, Any], role: str, content: str) -> None:
    messages = list(state.get("agent_messages") or [])
    messages.append({"role": role, "content": content})
    # Keep the first message (description) and the most recent exchange only.
    if len(messages) > 26:
        messages = messages[:1] + messages[-22:]
    state["agent_messages"] = messages


def _model_call(state: dict[str, Any], settings: Settings, messages: list[dict[str, str]]) -> str:
    state["model_calls"] += 1
    raw = llm_client._call_gemini_resilient(settings, _system_prompt(), messages)
    return raw if isinstance(raw, str) else ""


def _lookup_observation(state: dict[str, Any], topic_id: str) -> str:
    obs: dict[str, Any] = {
        "action": "lookup_topic",
        "topic_id": topic_id,
        "name": ROUTING_TOPIC_LABELS.get(topic_id, topic_id),
        "checklist_topic": topic_id in CHECKLIST_TOPICS,
        "known_facts": _facts_for_prompt(state),
    }
    if topic_id in CHECKLIST_TOPICS:
        status, _refs, _special = _classify_topic(topic_id, state["facts"], bool(state["label_intent"]))
        obs["preliminary_section"] = status
        obs["note"] = (
            "Preliminary placement from current facts only; code will rebuild all items with the final facts. "
            "Do not write duties, penalties or checklist text."
        )
    else:
        obs["preliminary_section"] = "not_in_checklist"
        obs["note"] = "This topic is a valid lookup id but is not one of the checklist topics."
    return json.dumps(obs, ensure_ascii=False)


def _fallback_entry(state: dict[str, Any], reason: str, steps: list[str]) -> dict[str, Any]:
    """Leave the model loop permanently and continue with the fixed questionnaire."""
    lang = state["language"]
    state["mode"] = "questionnaire"
    state["fallback"] = True
    if not state["fallback_reason"]:
        state["fallback_reason"] = reason
    step_key = {
        "no_key": "step_fallback",
        "model_error": "step_error",
        "invalid_reply": "step_invalid",
        "call_limit": "step_call_limit",
    }.get(reason, "step_fallback")
    _record(state, steps, i18n.text(lang, step_key))
    return _advance_fallback(state, steps)


def _run_agent_loop(state: dict[str, Any], settings: Settings, steps: list[str]) -> dict[str, Any]:
    lang = state["language"]
    while True:
        if state["steps_used"] >= MAX_STEPS:
            _record(state, steps, i18n.text(lang, "step_limit"))
            return _finish_checklist(state, steps)
        if state["model_calls"] >= MAX_MODEL_CALLS:
            return _fallback_entry(state, "call_limit", steps)
        if state["invalid_replies"] >= 2:
            return _fallback_entry(state, "invalid_reply", steps)

        messages = list(state.get("agent_messages") or [])
        try:
            raw = _model_call(state, settings, messages)
        except Exception:  # noqa: BLE001 - provider/SDK/network errors all mean fallback
            return _fallback_entry(state, "model_error", steps)

        _append_agent(state, "assistant", raw)
        try:
            action = parse_action(raw)
        except ActionError as exc:
            state["invalid_replies"] += 1
            if state["invalid_replies"] >= 2:
                return _fallback_entry(state, "invalid_reply", steps)
            _append_agent(
                state,
                "user",
                f"Observation: invalid reply ({exc}). Reply with ONLY one strict JSON action from the allowed list.",
            )
            continue

        kind = action["action"]

        if kind == "ask_question":
            fid = action["fact_id"]
            if fid in state["skipped"]:
                state["steps_used"] += 1
                _record(state, steps, i18n.text(lang, "step_already_known"))
                _append_agent(
                    state,
                    "user",
                    f"Observation: fact {fid} was skipped by the user and stays unknown. Ask a different unanswered fact or choose build_checklist.",
                )
                continue
            if state["facts"].get(fid) is not None:
                state["steps_used"] += 1
                _record(state, steps, i18n.text(lang, "step_already_known"))
                _append_agent(
                    state,
                    "user",
                    f"Observation: fact {fid} is already known ({state['facts'][fid]}). Ask a different unanswered fact or choose build_checklist.",
                )
                continue
            state["steps_used"] += 1
            return _ask_fact(state, fid, steps)

        if kind == "lookup_topic":
            tid = action["topic_id"]
            state["steps_used"] += 1
            if tid not in state["looked_up"]:
                state["looked_up"].append(tid)
            _record(
                state,
                steps,
                i18n.text(lang, "step_lookup").format(topic=i18n.topic_name(lang, tid) if tid in CHECKLIST_TOPICS else ROUTING_TOPIC_LABELS.get(tid, tid)),
            )
            _append_agent(state, "user", "Observation: " + _lookup_observation(state, tid))
            continue

        if kind == "build_checklist":
            state["steps_used"] += 1
            _record(state, steps, i18n.text(lang, "step_building"))
            return _finish_checklist(state, steps)

        if kind == "out_of_scope":
            state["steps_used"] += 1
            _record(state, steps, i18n.text(lang, "step_out_of_scope"))
            return _finish_out_of_scope(state, steps)


def _advance_fallback(state: dict[str, Any], steps: list[str]) -> dict[str, Any]:
    """Fixed questionnaire: ask the next needed unanswered fact or build."""
    lang = state["language"]
    if state["steps_used"] >= MAX_STEPS:
        _record(state, steps, i18n.text(lang, "step_limit"))
        return _finish_checklist(state, steps)
    nxt = _next_needed_fact(state)
    if nxt is None:
        return _finish_checklist(state, steps)
    state["steps_used"] += 1
    return _ask_fact(state, nxt, steps)


def _fact_needed(fact_id: str, facts: dict[str, Any]) -> bool:
    activity = facts.get("business_activity")
    if activity == "crypto":
        return False
    if fact_id == "business_activity":
        return True
    if fact_id == "sells_online":
        return True
    if fact_id == "collects_personal_data":
        return True
    if fact_id in ("data_hosting", "sends_marketing"):
        return facts.get("collects_personal_data") != "none"
    if fact_id == "company_form":
        return True
    return False


def _next_needed_fact(state: dict[str, Any]) -> str | None:
    facts = state["facts"]
    skipped = set(state.get("skipped") or [])
    for fid in FACT_ORDER:
        if fid in skipped or facts.get(fid) is not None:
            continue
        if _fact_needed(fid, facts):
            return fid
    return None


# ---------------------------------------------------------------------------
# Terminal states
# ---------------------------------------------------------------------------


def _finish_checklist(state: dict[str, Any], steps: list[str]) -> dict[str, Any]:
    lang = state["language"]
    state["pending_fact"] = None
    state["confirm_fact"] = None
    state["checklist"] = build_checklist(state)
    state["stage"] = "done"
    state["final"] = {"status": "checklist"}
    if not steps or steps[-1] != i18n.text(lang, "step_building"):
        _record(state, steps, i18n.text(lang, "step_building"))
    return _payload(state, steps)


def _finish_out_of_scope(state: dict[str, Any], steps: list[str]) -> dict[str, Any]:
    state["pending_fact"] = None
    state["confirm_fact"] = None
    state["stage"] = "done"
    state["final"] = {"status": "out_of_scope"}
    return _payload(state, steps)


def _finish_refused(state: dict[str, Any], steps: list[str]) -> dict[str, Any]:
    lang = state["language"]
    state["pending_fact"] = None
    state["confirm_fact"] = None
    state["stage"] = "done"
    state["refusal"] = build_refusal_message(lang)
    state["final"] = {"status": "refused"}
    _record(state, steps, i18n.text(lang, "step_refused"))
    return _payload(state, steps)


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def start_check(state: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Run the first turn after the user's business description."""
    steps: list[str] = []
    lang = state["language"]
    description = state["description"]

    if is_evasion_request(description):
        return _finish_refused(state, steps)

    _record(state, steps, i18n.text(lang, "step_reading"))
    extracted = extract_facts(description)
    for fid, value in extracted["facts"].items():
        if value is not None:
            state["facts"][fid] = value
    state["label_intent"] = bool(extracted.get("label_intent"))

    use_agent = settings.active_provider() == "gemini" and bool((settings.gemini_api_key or "").strip())
    if not use_agent:
        state["mode"] = "questionnaire"
        state["fallback"] = True
        state["fallback_reason"] = "no_key"
        _record(state, steps, i18n.text(lang, "step_fallback"))
        return _advance_fallback(state, steps)

    state["mode"] = "agent"
    state["agent_messages"] = [{"role": "user", "content": _initial_agent_content(state)}]
    return _run_agent_loop(state, settings, steps)


def handle_check_answer(
    state: dict[str, Any],
    settings: Settings,
    answer: str | None = None,
    action: str = "answer",
    fact_id: str | None = None,
) -> dict[str, Any]:
    """Handle a button click, free-text answer, skip or 'build now'."""
    if not state or not state.get("active"):
        raise CheckError("No check is active. Start by describing your business.")
    if state.get("stage") != "collecting":
        raise CheckError("This check is already finished. Choose Start over to run it again.")
    if action not in ("answer", "skip", "build"):
        raise CheckError("Unknown action.")
    if fact_id is not None and fact_id not in FACTS:
        raise CheckError("Unknown fact_id.")

    steps: list[str] = []
    lang = state["language"]
    pending = state.get("pending_fact")
    target = fact_id or pending

    if action == "build":
        state["pending_fact"] = None
        state["confirm_fact"] = None
        _record(state, steps, i18n.text(lang, "step_build_now"))
        return _finish_checklist(state, steps)

    if target is None or target not in FACTS:
        raise CheckError("No question is waiting for an answer.")

    if action == "skip":
        state["facts"][target] = None
        skipped = list(state.get("skipped") or [])
        if target not in skipped:
            skipped.append(target)
        state["skipped"] = skipped
        state["pending_fact"] = None
        state["confirm_fact"] = None
        _record(state, steps, i18n.text(lang, "step_skipped"))
        if state["mode"] == "agent":
            _append_agent(
                state,
                "user",
                f"Observation: the user skipped fact {target}. It stays unknown (never treated as 'no'). Ask another question or choose build_checklist.",
            )
            return _run_agent_loop(state, settings, steps)
        return _advance_fallback(state, steps)

    # action == "answer"
    text = (answer or "").strip()
    if not text:
        raise CheckError("Please choose an option or type an answer.")
    if len(text) > MAX_ANSWER_CHARS:
        raise CheckError(f"Answer is too long (maximum {MAX_ANSWER_CHARS} characters).")
    if is_evasion_request(text):
        return _finish_refused(state, steps)

    raw_is_option = text in OPTION_KEYS[target]
    value = normalize_answer(target, text)
    if value is None or value not in OPTION_KEYS[target]:
        value = "other" if target == "business_activity" else "not_sure"
    # A free-text answer that sounds unsure is not silently recorded as a firm
    # answer (and never as "no"): ask the user to confirm it once. Choosing
    # "Not sure" explicitly is accepted as-is.
    if (
        value == "not_sure"
        and not raw_is_option
        and state.get("confirm_fact") != target
    ):
        return _ask_fact(state, target, steps, confirm=True)
    state["facts"][target] = value
    skipped = [f for f in (state.get("skipped") or []) if f != target]
    state["skipped"] = skipped
    state["pending_fact"] = None
    state["confirm_fact"] = None
    label = i18n.option_label(lang, target, value)
    _record(
        state,
        steps,
        i18n.text(lang, "step_answered").format(
            topic=f"{i18n.fact_label(lang, target)}: {label}"
        ),
    )
    if state["mode"] == "agent":
        _append_agent(
            state,
            "user",
            f"Observation: the user answered fact {target} with value {value} ({label}). "
            f"Current facts: {json.dumps(_facts_for_prompt(state), ensure_ascii=False)}. Choose the next single action.",
        )
        return _run_agent_loop(state, settings, steps)
    return _advance_fallback(state, steps)


# ---------------------------------------------------------------------------
# Code-built checklist (never drafted by the model)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _article_store() -> ArticleStore | None:
    try:
        return ArticleStore(ARTICLES_PATH)
    except Exception:  # noqa: BLE001 - reference records are optional enrichment
        return None


@lru_cache(maxsize=1)
def _article_index() -> dict[tuple[str, str], Any]:
    store = _article_store()
    if store is None:
        return {}
    try:
        return {(a.law_code, a.article): a for a in store.all_articles()}
    except Exception:  # noqa: BLE001
        return {}


def _source_articles(duty: Duty, lang: str) -> list[dict[str, str]]:
    """Existing article records behind a duty, for the checklist source block."""
    index = _article_index()
    out: list[dict[str, str]] = []
    for law_code, article in duty.checklist_articles():
        art = index.get((law_code, article))
        if art is None:
            continue
        if lang in i18n.AR_LANGS and getattr(art, "title_ar", ""):
            title = art.title_ar
        else:
            title = getattr(art, "title_en", "") or getattr(art, "title_ar", "")
        out.append(
            {
                "law_code": art.law_code,
                "article": art.article,
                "title": title,
                "portal": art.portal or "",
            }
        )
    return out


def _answer_label(lang: str, fact_id: str, value: str | None) -> str:
    if value is None:
        return i18n.text(lang, "not_answered")
    return i18n.option_label(lang, fact_id, value)


def _join(lang: str, parts: list[str]) -> str:
    sep = "، " if lang in i18n.AR_LANGS else ", "
    return sep.join(p for p in parts if p)


def _why(lang: str, template_key: str, refs: list[tuple[str, str | None]]) -> str:
    facts_txt = _join(lang, [i18n.fact_label(lang, fid) for fid, _ in refs])
    answers_txt = _join(lang, [_answer_label(lang, fid, val) for fid, val in refs])
    return i18n.text(lang, template_key).format(fact=facts_txt, answer=answers_txt)


def _data_status(facts: dict[str, Any]) -> str:
    """Return yes / none / unknown / uncertain for personal-data collection.

    None (unanswered) is 'unknown' and 'not_sure' is 'uncertain'; both become
    'may apply, ask a lawyer' and are never treated as 'no'.
    """
    collects = facts.get("collects_personal_data")
    marketing = facts.get("sends_marketing")
    if collects == "none" and marketing == "yes":
        return "uncertain"  # contradictory answers: stay conservative
    if collects in YES_DATA:
        return "yes"
    if collects == "not_sure":
        return "uncertain"
    if collects is None:
        return "unknown"
    return "none"


def _data_uncertain_refs(facts: dict[str, Any]) -> list[tuple[str, str | None]]:
    collects = facts.get("collects_personal_data")
    marketing = facts.get("sends_marketing")
    if collects == "none" and marketing == "yes":
        return [("collects_personal_data", collects), ("sends_marketing", marketing)]
    return [("collects_personal_data", collects)]


def _classify_topic(
    topic: str, facts: dict[str, Any], label_intent: bool
) -> tuple[str, list[tuple[str, str | None]], str]:
    """Place one checklist topic into applies / may_apply / not_covered.

    Returns ``(status, refs, special)``. Rules only use answers the user gave;
    an unanswered fact never selects ``not_covered`` for the topic that
    depends on it.
    """
    activity = facts.get("business_activity")
    collects = facts.get("collects_personal_data")
    hosting = facts.get("data_hosting")
    marketing = facts.get("sends_marketing")
    form = facts.get("company_form")

    # Crypto is a total ban: it is the only "applies" item, everything else is
    # explicitly not covered so the checklist stays short and accurate.
    if activity == "crypto":
        if topic == "crypto":
            return "applies", [("business_activity", activity)], ""
        return "not_covered", [], "crypto_priority"

    if topic == "crypto":
        if activity in ("ecommerce", "saas", "services", "other"):
            return "not_covered", [("business_activity", activity)], ""
        return "may_apply", [("business_activity", activity)], ""

    if topic == "ecommerce":
        sells = facts.get("sells_online")
        if sells == "yes":
            return "applies", [("sells_online", sells)], ""
        if sells == "no":
            return "not_covered", [("sells_online", sells)], ""
        return "may_apply", [("sells_online", sells)], ""

    if topic == "company_creation":
        if form == "not_created":
            return "applies", [("company_form", form)], ""
        if form in (None, "not_sure"):
            return "may_apply", [("company_form", form)], ""
        return "not_covered", [("company_form", form)], ""

    if topic == "auto_entrepreneur":
        if form == "auto_entrepreneur":
            return "applies", [("company_form", form)], ""
        if form == "not_created":
            return "may_apply", [("company_form", form)], "choice"
        if form in (None, "not_sure"):
            return "may_apply", [("company_form", form)], ""
        return "not_covered", [("company_form", form)], ""

    if topic == "sas":
        if form == "sas":
            return "applies", [("company_form", form)], ""
        if form == "not_created":
            return "may_apply", [("company_form", form)], "choice"
        if form in (None, "not_sure"):
            return "may_apply", [("company_form", form)], ""
        return "not_covered", [("company_form", form)], ""

    if topic == "startup_label":
        if form == "sas":
            return "applies", [("company_form", form)], ""
        if label_intent:
            return "applies", [], "label_intent"
        if form == "auto_entrepreneur":
            return "not_covered", [("company_form", form)], ""
        if form in ("not_created", "eurl_sarl", "other_existing"):
            return "may_apply", [("company_form", form)], "choice"
        return "may_apply", [("company_form", form)], ""

    ds = _data_status(facts)

    if topic == "data_sensitive":
        # Sensitive data is prohibited unless an Art. 18 exception applies.
        # Only an explicit "sensitive" answer makes it apply; "mixed" and
        # unanswered/uncertain answers stay in "may apply" so the user is sent
        # to a lawyer before collecting anything.
        if collects == "sensitive":
            return "applies", [("collects_personal_data", collects)], ""
        if collects == "mixed":
            return "may_apply", [("collects_personal_data", collects)], "sensitive_mixed"
        if ds in ("unknown", "uncertain"):
            return "may_apply", _data_uncertain_refs(facts), "sensitive_maybe"
        return "not_covered", [("collects_personal_data", collects)], ""

    if topic in ("data_consent", "data_declare", "data_protect", "data_dpo"):
        if ds == "yes":
            return "applies", [("collects_personal_data", collects)], ""
        if ds == "none":
            return "not_covered", [("collects_personal_data", collects)], ""
        if ds == "uncertain":
            return "may_apply", _data_uncertain_refs(facts), ""
        return "may_apply", [("collects_personal_data", collects)], ""

    if topic == "data_transfer":
        if ds == "none":
            return "not_covered", [("collects_personal_data", collects)], ""
        if ds == "yes":
            if hosting == "abroad_cloud":
                return "applies", [
                    ("collects_personal_data", collects),
                    ("data_hosting", hosting),
                ], ""
            if hosting in ("algeria_self", "algeria_provider"):
                return "not_covered", [("data_hosting", hosting)], ""
            return "may_apply", [("data_hosting", hosting)], ""
        # Personal-data collection is unknown/uncertain.
        if hosting in ("algeria_self", "algeria_provider"):
            return "not_covered", [("data_hosting", hosting)], ""
        if hosting == "abroad_cloud":
            return "may_apply", _data_uncertain_refs(facts), ""
        return "may_apply", _data_uncertain_refs(facts) + [("data_hosting", hosting)], ""

    if topic == "hosting_contract":
        if ds == "none":
            return "not_covered", [("collects_personal_data", collects)], ""
        if hosting in ("abroad_cloud", "algeria_provider"):
            if ds == "yes":
                return "applies", [
                    ("collects_personal_data", collects),
                    ("data_hosting", hosting),
                ], ""
            return "may_apply", _data_uncertain_refs(facts), ""
        if hosting == "algeria_self":
            return "not_covered", [("data_hosting", hosting)], ""
        if ds == "yes":
            return "may_apply", [("data_hosting", hosting)], ""
        return "may_apply", _data_uncertain_refs(facts) + [("data_hosting", hosting)], ""

    if topic == "data_marketing":
        if ds == "none":
            return "not_covered", [("collects_personal_data", collects)], ""
        if marketing == "yes":
            if ds == "yes":
                return "applies", [("sends_marketing", marketing)], ""
            return "may_apply", _data_uncertain_refs(facts), ""
        if marketing == "no":
            return "not_covered", [("sends_marketing", marketing)], ""
        if ds == "yes":
            return "may_apply", [("sends_marketing", marketing)], ""
        return "may_apply", _data_uncertain_refs(facts) + [("sends_marketing", marketing)], ""

    return "not_covered", [], ""


_GROUP_ORDER: tuple[str, ...] = ("online", "company", "data", "crypto")
_GROUP_TITLE_KEYS: dict[str, str] = {
    "online": "group_online",
    "company": "group_company",
    "data": "group_data",
    "crypto": "group_crypto",
}


def _group_for_topic(topic: str) -> str:
    if topic == "ecommerce":
        return "online"
    if topic in ("company_creation", "auto_entrepreneur", "sas", "startup_label"):
        return "company"
    if topic == "crypto":
        return "crypto"
    return "data"


def _may_apply_groups(lang: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group the uncertain items into a few short localized sub-sections."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        grouped.setdefault(_group_for_topic(item["topic_id"]), []).append(item)
    return [
        {
            "id": gid,
            "title": i18n.text(lang, _GROUP_TITLE_KEYS[gid]),
            "items": grouped[gid],
        }
        for gid in _GROUP_ORDER
        if grouped.get(gid)
    ]


def build_checklist(state: dict[str, Any]) -> dict[str, Any]:
    """Build the full localized checklist from curated duty/article records.

    Nothing in this function reads model output: every duty (what), reason
    (why), risk and source comes from ``TOPIC_DUTIES``/``ArticleStore`` and the
    user's own structured answers.
    """
    lang = state["language"]
    facts = dict(state.get("facts") or {})
    label_intent = bool(state.get("label_intent"))
    # SAS and the Startup label are only shown when the user actually mentions
    # them or already has that form; crypto keeps its one-item ban checklist.
    show_label_topics = facts.get("business_activity") != "crypto" and (
        label_intent or facts.get("company_form") == "sas"
    )

    buckets: dict[str, list[dict[str, Any]]] = {
        "applies": [],
        "may_apply": [],
        "not_covered": [],
    }

    for topic in CHECKLIST_TOPICS:
        if topic in ("sas", "startup_label") and not show_label_topics:
            continue
        duty = TOPIC_DUTIES[topic]
        status, refs, special = _classify_topic(topic, facts, label_intent)
        must_text, risk_text = duty.checklist_text(lang)

        if status == "applies":
            why = (
                i18n.text(lang, "why_label_intent")
                if special == "label_intent"
                else _why(lang, "why_applies", refs)
            )
            what = must_text
            risk = risk_text
        elif status == "may_apply":
            if special == "sensitive_mixed":
                why = _why(lang, "why_sensitive_mixed", refs)
            elif special == "sensitive_maybe":
                why = _why(lang, "why_sensitive_maybe", refs)
            else:
                why = _why(lang, "why_maybe_choice" if special == "choice" else "why_maybe", refs)
            what = must_text
            risk = risk_text
        else:
            why = (
                i18n.text(lang, "why_crypto_priority")
                if special == "crypto_priority"
                else _why(lang, "why_not_covered", refs)
            )
            what = i18n.text(lang, "not_covered_what")
            risk = i18n.text(lang, "not_covered_risk")

        item = {
            "topic_id": topic,
            "title": i18n.topic_name(lang, topic),
            "status": status,
            "what": what,
            "why": why,
            "risk": risk,
            "source": duty.checklist_refs_text(lang) or duty.law_code,
            "law_code": duty.law_code,
            "articles": [f"{law} {art}" for law, art in duty.checklist_articles()],
            "source_articles": _source_articles(duty, lang),
            "portals": list(duty.portals),
        }
        buckets[status].append(item)

    if any(item["topic_id"] == "data_sensitive" for item in buckets["applies"]):
        buckets["applies"].sort(
            key=lambda item: 0 if item["topic_id"] == "data_sensitive" else 1
        )

    sections = [
        {
            "id": "applies",
            "title": i18n.text(lang, "section_applies"),
            "items": buckets["applies"],
        },
        {
            "id": "may_apply",
            "title": i18n.text(lang, "section_may_apply"),
            "items": buckets["may_apply"],
            "groups": _may_apply_groups(lang, buckets["may_apply"]),
        },
        {
            "id": "not_covered",
            "title": i18n.text(lang, "section_not_covered"),
            "items": buckets["not_covered"],
        },
    ]
    facts_summary = [
        {
            "fact_id": fid,
            "label": i18n.fact_label(lang, fid),
            "value": facts.get(fid),
            "answer": _answer_label(lang, fid, facts.get(fid)),
        }
        for fid in FACT_ORDER
    ]
    return {
        "language": lang,
        "built_by": "code",
        "sections": sections,
        "facts_summary": facts_summary,
        "counts": {
            "applies": len(buckets["applies"]),
            "may_apply": len(buckets["may_apply"]),
            "not_covered": len(buckets["not_covered"]),
        },
        "not_legal_advice": i18n.beta_label(lang),
        "disclaimer": i18n.text(lang, "final_disclaimer"),
    }

