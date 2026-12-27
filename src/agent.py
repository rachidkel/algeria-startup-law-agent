"""Core agent orchestrator combining guardrails, article store, planner, retrieval, and citation verifier."""

from __future__ import annotations

import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from pathlib import Path
from threading import Lock
from typing import Callable

from .arabic_nlp import expand_article_ids, find_article_mentions, find_law_mentions
from .article_store import ArticleStore, LegalArticle
from .config import ARTICLES_PATH, CUSTOM_DIR, DB_PATH, SYSTEM_PROMPT_PATH, Settings
from .guardrails import (
    build_refusal_message,
    detect_language,
    is_evasion_request,
    missing_intake_questions,
)
from .ingest import ingest_text
from .kb_loader import LegalChunk, load_knowledge_base
from .llm_client import classify_evasion_intent, generate_answer
from .obligations import Duty, select_duties
from .query_planner import build_query_plan, is_breach_query
from .retriever import LegalRetriever, RetrievalResult
from .verifier import VerificationReport, _nearest_law, _split_sentences, verify_citations


_PENALTY_INTENT_RE = re.compile(
    r"\b(?:penalt(?:y|ies)|fines?|sanctions?|peines?|amendes?)\b|عقوب|غرام",
    re.IGNORECASE,
)


def _has_penalty_intent(*texts: str) -> bool:
    return any(_PENALTY_INTENT_RE.search(t or "") for t in texts)


def _is_penalty_article(art: LegalArticle) -> bool:
    title = f"{art.title_en} {art.title_ar}".lower()
    return "penalty" in title or "fine" in title or "عقوب" in title or "غرام" in title


@dataclass(frozen=True)
class AgentResponse:
    """Structured response returned by StartupLawAgent."""

    answer: str
    language: str
    mode: str
    citations: tuple[str, ...] = field(default_factory=tuple)
    portals: tuple[str, ...] = field(default_factory=tuple)
    retrieved_sections: tuple[str, ...] = field(default_factory=tuple)
    sub_queries: tuple[str, ...] = field(default_factory=tuple)
    interactions: tuple[str, ...] = field(default_factory=tuple)
    matched_articles: tuple[str, ...] = field(default_factory=tuple)
    faithfulness_score: float = 1.0
    unverified_citations: tuple[str, ...] = field(default_factory=tuple)
    article_evidence: tuple[dict[str, str], ...] = field(default_factory=tuple)
    is_complex: bool = False
    refused: bool = False
    fallback_reason: str = ""
    cached: bool = False


class StartupLawAgent:
    """Stateful conversational agent for Algerian startup and personal data law."""

    def __init__(
        self,
        settings: Settings | None = None,
        custom_dir: Path = CUSTOM_DIR,
        articles_path: Path = ARTICLES_PATH,
        db_path: Path = DB_PATH,
    ) -> None:
        self.settings = settings or Settings()
        self.custom_dir = custom_dir
        self.manifest, self.chunks = load_knowledge_base(custom_dir=self.custom_dir)
        self.retriever = LegalRetriever(self.chunks)
        self.article_store = ArticleStore(articles_path=articles_path, db_path=db_path)
        self.system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
        self.history: list[dict[str, str]] = []
        self._cache: OrderedDict[tuple[str, ...], tuple[float, AgentResponse]] = OrderedDict()
        self._cache_lock = Lock()
        self._cache_max = 64

    def clear_cache(self) -> None:
        """Drop every cached answer (used after knowledge-base changes)."""
        with self._cache_lock:
            self._cache.clear()

    def _cache_get(self, key: tuple[str, ...]) -> AgentResponse | None:
        now = time.monotonic()
        with self._cache_lock:
            item = self._cache.get(key)
            if item is None:
                return None
            expires_at, response = item
            if expires_at <= now:
                self._cache.pop(key, None)
                return None
            self._cache.move_to_end(key)
            return response

    def _cache_put(self, key: tuple[str, ...], response: AgentResponse) -> None:
        ttl = self.settings.answer_cache_ttl_seconds
        if ttl <= 0:
            return
        with self._cache_lock:
            self._cache[key] = (time.monotonic() + ttl, response)
            self._cache.move_to_end(key)
            while len(self._cache) > self._cache_max:
                self._cache.popitem(last=False)

    def reload_knowledge_base(self) -> int:
        """Reload all curated, custom Arabic/multilingual, and PDF knowledge chunks."""
        self.manifest, self.chunks = load_knowledge_base(custom_dir=self.custom_dir)
        self.retriever = LegalRetriever(self.chunks)
        self.clear_cache()
        return len(self.chunks)

    def ingest_custom_data(
        self,
        text: str,
        title: str,
        legal_texts: list[str] | None = None,
        portals: list[str] | None = None,
        filename: str | None = None,
    ) -> tuple[Path, int]:
        """Save new Arabic or multilingual legal text and immediately re-index the agent."""
        saved_path = ingest_text(
            text=text,
            title=title,
            legal_texts=legal_texts,
            portals=portals,
            filename=filename,
            custom_dir=self.custom_dir,
        )
        total_chunks = self.reload_knowledge_base()
        return saved_path, total_chunks

    def reset(self) -> None:
        """Clear conversation history."""
        self.history.clear()

    def _is_evasion_request(self, question: str) -> bool:
        """Refuse clear evasion requests via regex; use the live model for rephrasings.

        The deterministic regex guardrail runs first and remains the offline fallback.
        When a live model is configured, questions the regex does not catch are sent
        to the model intent classifier, which can only add refusals, never remove them.
        """
        if is_evasion_request(question):
            return True
        if self.settings.active_provider() != "offline":
            if classify_evasion_intent(self.settings, question) is True:
                return True
        return False

    _BREACH_PRIORITY: tuple[tuple[str, str], ...] = (
        ("18-07", "43"),
        ("18-07", "66"),
        ("18-07", "38"),
        ("25-11", "45 bis 8"),
        ("18-07", "65"),
    )

    def _gather_articles(self, query: str, sub_queries: list[str]) -> list[LegalArticle]:
        """Collect exact law/article matches plus top FTS5 article hits without duplicates."""
        seen: set[tuple[str, str]] = set()
        articles: list[LegalArticle] = []

        def add(art: LegalArticle) -> None:
            key = (art.law_code, art.article)
            if key not in seen:
                seen.add(key)
                articles.append(art)

        if is_breach_query(query) or any(is_breach_query(sq) for sq in sub_queries):
            order = {key: idx for idx, key in enumerate(self._BREACH_PRIORITY)}
            priority_hits = [
                art
                for art in self.article_store.all_articles()
                if (art.law_code, art.article) in order
            ]
            for art in sorted(priority_hits, key=lambda a: order[(a.law_code, a.article)]):
                add(art)

        for q in [query, *sub_queries]:
            for art in self.article_store.lookup_exact(q):
                add(art)

        if len(sub_queries) >= 2:
            for q in sub_queries:
                for art in self.article_store.search_fts(q, limit=2):
                    add(art)

        if len(articles) < 4:
            for art in self.article_store.search_fts(query, limit=4):
                add(art)

        for q in [query, *sub_queries]:
            if _has_penalty_intent(q):
                articles.sort(key=lambda a: 0 if _is_penalty_article(a) else 1)
                break

        return articles[:6]

    def _duty_evidence_articles(self, duties: list[Duty]) -> list[LegalArticle]:
        """Resolve the articles cited in the selected duty/consequence lines for citation verification.

        The four-line answer includes "What you must do" and "If you don't" lines whose
        article citations must be checked against real corpus records too. They are kept
        separate from the displayed `matched_articles` list so the proof drawer stays focused.
        """
        all_articles = self.article_store.all_articles()
        by_law: dict[str, list[LegalArticle]] = {}
        for art in all_articles:
            by_law.setdefault(art.law_code, []).append(art)

        wanted: list[tuple[str, str]] = []
        for duty in duties:
            text = f"{duty.must.get('en', '')}\n{duty.if_not.get('en', '')}"
            for segment in _split_sentences(text):
                laws = find_law_mentions(segment)
                for a_start, a_end, article_id in find_article_mentions(segment):
                    law = _nearest_law((a_start, a_end), laws) if laws else duty.law_code
                    if law is None:
                        law = duty.law_code
                    candidate_laws = [law]
                    # Law 25-11 inserted articles into Law 18-07; a general duty may
                    # refer to a 18-07 article (e.g. Art. 43) from the 25-11 entry.
                    if law == "25-11":
                        candidate_laws.append("18-07")
                    elif law == "18-07":
                        candidate_laws.append("25-11")
                    for candidate_law in candidate_laws:
                        if any((candidate_law, article_id) not in wanted for _ in [0]):
                            wanted.append((candidate_law, article_id))

        resolved: list[LegalArticle] = []
        seen: set[tuple[str, str]] = set()
        for law, article_id in wanted:
            target_ids = expand_article_ids([article_id])
            for art in by_law.get(law, []):
                if target_ids & expand_article_ids([art.article]):
                    key = (art.law_code, art.article)
                    if key not in seen:
                        seen.add(key)
                        resolved.append(art)
        return resolved

    def _articles_for_duties(self, duties: list[Duty]) -> list[LegalArticle] | None:
        """Return only the articles backing the selected topics, in topic order."""
        wanted: list[tuple[str, str]] = []
        for duty in duties:
            for pair in duty.articles:
                if pair not in wanted:
                    wanted.append(pair)
        if not wanted:
            if duties and all(d.topic in ("generic", "unknown") for d in duties):
                return []
            return None
        by_key = {(a.law_code, a.article): a for a in self.article_store.all_articles()}
        resolved = [by_key[pair] for pair in wanted if pair in by_key]
        return resolved or None

    def ask(
        self,
        query: str,
        history: list[dict[str, str]] | None = None,
        on_delta: Callable[[str], None] | None = None,
    ) -> AgentResponse:
        """Answer a simple, exact-article, or complex multi-reference founder legal question.

        `history` lets a web session keep its own conversation; when omitted the
        agent's internal history list is used. `on_delta` receives streamed text chunks.
        """
        hist = self.history if history is None else history
        cleaned = query.strip()
        if not cleaned:
            return AgentResponse(
                answer="Please enter a question about Algerian startup or data protection law.",
                language="en",
                mode="guardrail",
            )

        lang = detect_language(cleaned)

        # Fresh single-turn questions are cached (bounded TTL/LRU) so repeated or
        # retried requests skip a slow provider round-trip. Follow-ups with history
        # are never cached because their meaning depends on the conversation.
        cache_key: tuple[str, ...] | None = None
        if not hist and self.settings.answer_cache_ttl_seconds > 0:
            cache_key = (
                cleaned,
                lang,
                self.settings.active_provider(),
                self.settings.gemini_model,
            )
            cached = self._cache_get(cache_key)
            if cached is not None:
                if on_delta is not None:
                    on_delta(cached.answer)
                hist.append({"role": "user", "content": cleaned})
                hist.append({"role": "assistant", "content": cached.answer})
                return replace(cached, cached=True)

        if self._is_evasion_request(cleaned):
            refusal = build_refusal_message(lang)
            hist.append({"role": "user", "content": cleaned})
            hist.append({"role": "assistant", "content": refusal})
            return AgentResponse(
                answer=refusal,
                language=lang,
                mode="guardrail_refusal",
                citations=(
                    "Law No. 18-07",
                    "Law No. 25-11",
                    "Law No. 18-05",
                    "Executive Decree No. 20-254",
                    "Law No. 22-23",
                ),
                portals=("https://startup.dz/", "https://espace-rt.anpdp.dz/", "https://sidjilcom.cnrc.dz/", "https://anae.dz/"),
                faithfulness_score=1.0,
                refused=True,
            )

        conversation_text = "\n".join(m["content"] for m in hist)
        intake_qs = missing_intake_questions(cleaned, conversation_text, lang)

        planning_query = cleaned
        if hist and len(cleaned.split()) <= 8:
            prev_user = " ".join(m["content"] for m in hist[-4:] if m["role"] == "user")
            if prev_user:
                planning_query = f"{prev_user}\n{cleaned}"

        plan = build_query_plan(planning_query, lang=lang)
        effective_k = max(self.settings.top_k, 8) if plan.is_complex else self.settings.top_k
        if plan.is_complex and lang in ("ar", "ary-dz"):
            # Arabic/Darija offline answers can only cite Arabic chunks, so pull a
            # wider candidate pool to keep every sub-question represented.
            effective_k = max(effective_k, 16)
        results: list[RetrievalResult] = self.retriever.retrieve_plan(plan, top_k=effective_k)
        matched_articles = self._gather_articles(cleaned, [sq.text for sq in plan.sub_queries])

        duties = select_duties(plan, matched_articles, limit=5)
        topic_articles = self._articles_for_duties(duties)
        if topic_articles is not None:
            matched_articles = topic_articles

        selection_out: dict = {}
        answer, mode, fallback_reason = generate_answer(
            settings=self.settings,
            system_prompt=self.system_prompt,
            user_query=cleaned,
            history=hist,
            plan=plan,
            results=results,
            matched_articles=matched_articles,
            lang=lang,
            intake_questions=intake_qs,
            on_delta=on_delta,
            selection_out=selection_out,
        )
        if selection_out.get("duties"):
            duties = list(selection_out["duties"])
            selected_articles = self._articles_for_duties(duties)
            if selected_articles is not None:
                matched_articles = selected_articles

        is_unknown = bool(duties) and all(d.topic == "unknown" for d in duties)

        matched_keys = {(a.law_code, a.article) for a in matched_articles}
        verification_articles = (
            []
            if is_unknown
            else matched_articles
            + [
                a
                for a in self._duty_evidence_articles(duties)
                if (a.law_code, a.article) not in matched_keys
            ]
        )
        report: VerificationReport = verify_citations(answer, results, verification_articles)
        unverified = tuple([*report.unverified_laws, *(f"Art. {a}" for a in report.unverified_articles)])
        if unverified and mode != "offline":
            answer += (
                f"\n\n> Citation verification notice: confirm {', '.join(unverified)} "
                "directly in the official JORADP text before relying on it."
            )

        hist.append({"role": "user", "content": cleaned})
        hist.append({"role": "assistant", "content": answer})

        citations: list[str] = []
        portals: list[str] = []
        sections: list[str] = []
        if not is_unknown:
            for art in matched_articles:
                label = f"Law/Decree {art.law_code} (Art. {art.article})"
                if label not in citations:
                    citations.append(label)
                if mode != "offline" and art.portal and art.portal not in portals:
                    portals.append(art.portal)
            for duty in duties:
                for p in duty.portals:
                    if p not in portals:
                        portals.append(p)
        for res in results:
            c: LegalChunk = res.chunk
            sections.append(f"{c.title} :: {c.section}")
            if is_unknown:
                # An unknown/out-of-scope answer must not leak retrieved citations.
                continue
            if mode == "offline" and not c.doc_id.startswith("custom_"):
                # Offline citations/portals follow the selected topic only, not every
                # loosely retrieved chunk (avoids unrelated laws in short answers).
                continue
            for t in c.legal_texts:
                if t not in citations:
                    citations.append(t)
            for p in c.official_portals:
                if p not in portals:
                    portals.append(p)

        evidence = tuple(
            {
                "law_code": art.law_code,
                "law_name": art.law_name,
                "law_name_ar": art.law_name_ar,
                "article": art.article,
                "title_en": art.title_en,
                "title_ar": art.title_ar,
                "body_en": art.body_en[:900],
                "body_ar": art.body_ar[:900],
                "portal": art.portal,
            }
            for art in matched_articles[:4]
        )
        response = AgentResponse(
            answer=answer,
            language=lang,
            mode=mode,
            citations=tuple(citations),
            portals=tuple(portals),
            retrieved_sections=tuple(sections),
            sub_queries=tuple(sq.text for sq in plan.sub_queries),
            interactions=plan.interactions,
            matched_articles=tuple(f"{a.law_code} Art. {a.article}" for a in matched_articles),
            faithfulness_score=report.faithfulness_score,
            unverified_citations=unverified,
            article_evidence=evidence,
            is_complex=plan.is_complex,
            refused=False,
            fallback_reason=fallback_reason,
        )
        if cache_key is not None and not fallback_reason:
            self._cache_put(cache_key, response)
        return response
