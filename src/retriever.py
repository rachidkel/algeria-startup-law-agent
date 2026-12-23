"""Multilingual hybrid retriever (BM25 + char/word TF-IDF + Arabic stemming + multi-query planner)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .arabic_nlp import (
    extract_legal_references,
    light_arabic_stems,
    normalize_arabic_and_latin,
)
from .kb_loader import LegalChunk
from .query_planner import QueryPlan

# Cross-lingual concept expansions across Arabic, Darija, French, and English.
SYNONYM_EXPANSIONS: dict[str, tuple[str, ...]] = {
    # Startup & labels
    "ستارتاب": ("startup", "label", "20-254", "25-311", "مؤسسة", "ناشئة"),
    "شركة ناشئة": ("startup", "label", "20-254", "25-311", "sas", "مؤسسة", "ناشئة"),
    "مؤسسة ناشئة": ("startup", "label", "20-254", "25-311", "sas"),
    "علامة": ("label", "startup", "scale-up", "innovative", "وسم"),
    "علامه": ("label", "startup", "scale-up", "innovative", "وسم"),
    "وسم": ("label", "startup", "scale-up", "innovative", "20-254", "25-311"),
    "مشروع مبتكر": ("innovative", "project", "projet", "innovant", "20-254"),
    "سكايل اب": ("scale-up", "25-311", "20%", "متسارعة"),
    "مؤسسة متسارعة": ("scale-up", "25-311", "20%", "3%", "r&d"),
    "محتضنة": ("incubator", "incubateur", "حاضنة"),
    "حاضنة": ("incubator", "incubateur"),
    "label": ("startup", "scale-up", "20-254", "25-311", "startup.dz"),
    "what do i get": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "what do i receive": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "qu'est-ce que j'obtiens": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "qu'est ce que j'obtiens": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "ماذا احصل": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "ماذا استفيد": ("benefits", "exemptions", "ibs", "vat", "tva", "customs", "sas", "years"),
    "scaleup": ("scale-up", "25-311", "20%"),
    "benefits": ("exemptions", "ibs", "vat", "tva", "customs", "sas"),
    "avantages": ("exemptions", "ibs", "vat", "tva", "customs", "sas"),
    "مزايا": ("exemptions", "ibs", "vat", "tva", "customs", "sas", "إعفاء"),
    "امتيازات": ("exemptions", "ibs", "vat", "tva", "customs", "sas", "إعفاء"),
    # Company creation & legal forms
    "شركة": ("company", "creation", "sarl", "eurl", "sas", "cnrc"),
    "شركه": ("company", "creation", "sarl", "eurl", "sas", "cnrc"),
    "charika": ("company", "creation", "sarl", "eurl", "sas", "cnrc"),
    "تاسيس": ("company", "creation", "cnrc", "notary", "nif"),
    "انشاء": ("company", "creation", "cnrc", "notary", "nif"),
    "سجل تجاري": ("cnrc", "commercial", "register", "sidjilcom"),
    "registre": ("cnrc", "commercial", "register", "sidjilcom"),
    "موثق": ("notary", "notaire", "statuts", "articles"),
    "notaire": ("notary", "statuts", "articles", "capital"),
    "راسمال": ("capital", "100,000", "15-20", "bank"),
    "راس المال": ("capital", "100,000", "15-20", "bank"),
    "rasmal": ("capital", "100,000", "15-20", "bank"),
    "اجنبي": ("foreign", "ownership", "51/49", "22-18", "aapi", "100%"),
    "اجانب": ("foreign", "ownership", "51/49", "22-18", "aapi", "100%"),
    "foreigner": ("foreign", "ownership", "51/49", "22-18", "aapi"),
    "etranger": ("foreign", "ownership", "51/49", "22-18", "aapi"),
    "france": ("foreign", "ownership", "51/49", "22-18", "aapi"),
    "100%": ("foreign", "ownership", "51/49", "22-18"),
    # Data protection & cloud
    "معطيات": ("personal", "data", "18-07", "25-11", "anpdp"),
    "بيانات": ("personal", "data", "18-07", "25-11", "anpdp"),
    "donnees": ("personal", "data", "18-07", "25-11", "anpdp"),
    "database": ("database", "personal", "data", "anpdp", "declaration", "18-07"),
    "قاعدة بيانات": ("database", "personal", "data", "anpdp", "declaration", "18-07"),
    "base": ("database", "personal", "data", "anpdp", "declaration"),
    "phone": ("personal", "data", "consent", "anpdp", "18-07"),
    "telephone": ("personal", "data", "consent", "anpdp", "18-07"),
    "هاتف": ("personal", "data", "consent", "anpdp", "18-07"),
    "aws": ("cross-border", "transfer", "foreign", "cloud", "44", "45", "localization", "anpdp", "خارج"),
    "gcp": ("cross-border", "transfer", "foreign", "cloud", "44", "45", "anpdp"),
    "azure": ("cross-border", "transfer", "foreign", "cloud", "44", "45", "anpdp"),
    "cloud": ("cross-border", "transfer", "foreign", "cloud", "44", "45", "localization"),
    "hosting": ("hosting", "localization", "algeria", "18-05", "cross-border"),
    "hebergement": ("hosting", "localization", "algeria", "18-05", "cross-border"),
    "heberger": ("hosting", "localization", "algeria", "18-05", "cross-border", ".com.dz", "article"),
    "algerie": ("algeria", "local", "cnrc", "anpdp"),
    "site": ("website", "e-commerce", "18-05", ".dz", "hosting"),
    "استضافة": ("hosting", "localization", "algeria", "18-05", "cross-border", "توطين"),
    "استضافه": ("hosting", "localization", "algeria", "18-05", "cross-border", "توطين"),
    "توطين": ("hosting", "localization", "algeria", "18-05", "25-11", "44"),
    "سحابة": ("cloud", "cross-border", "transfer", "anpdp", "44"),
    "سحابه": ("cloud", "cross-border", "transfer", "anpdp", "44"),
    "خارج": ("cross-border", "transfer", "abroad", "44", "45", "anpdp", "نقل"),
    "نقل": ("transfer", "cross-border", "abroad", "44", "45", "67", "18-07", "anpdp"),
    "تصريح": ("declaration", "authorization", "anpdp", "espace-rt", "12", "13", "56", "18-07"),
    "ترخيص": ("authorization", "declaration", "anpdp", "12", "13", "44", "56", "18-07"),
    "موافقة": ("consent", "explicit", "art", "7", "55", "18-07"),
    "موافقه": ("consent", "explicit", "art", "7", "55", "18-07"),
    "تسريب": ("breach", "notification", "5", "days", "45", "bis", "43", "66"),
    "خرق": ("breach", "notification", "43", "66", "45", "مكرر", "18-07"),
    "breach": ("breach", "notification", "43", "66", "45", "bis", "18-07"),
    "declare": ("declaration", "authorization", "anpdp", "12", "13", "56", "18-07"),
    "declaring": ("declaration", "declare", "anpdp", "12", "13", "56", "18-07"),
    "declaration": ("declare", "authorization", "anpdp", "12", "13", "56", "18-07"),
    "declarations": ("declaration", "declare", "anpdp", "12", "13", "56", "18-07"),
    "declarer": ("declaration", "declare", "anpdp", "12", "13", "56", "18-07"),
    "consent": ("consent", "explicit", "7", "55", "18-07", "anpdp"),
    "consentement": ("consent", "explicit", "7", "55", "18-07", "anpdp"),
    "transfer": ("cross-border", "transfer", "abroad", "44", "45", "67", "18-07", "anpdp"),
    "transfert": ("transfer", "cross-border", "abroad", "44", "45", "67", "18-07", "anpdp"),
    "transferring": ("transfer", "cross-border", "abroad", "44", "67", "anpdp"),
    "abroad": ("transfer", "cross-border", "44", "67", "anpdp"),
    "etranger": ("transfer", "cross-border", "abroad", "44", "67", "anpdp"),
    "penalty": ("penalty", "fine", "sanction", "amende"),
    "penalties": ("penalty", "fine", "sanction", "amende"),
    "peine": ("penalty", "fine", "sanction", "amende"),
    "عقوبه": ("penalty", "fine", "sanction", "amende"),
    "غرامه": ("fine", "penalty", "sanction", "amende"),
    "dpo": ("dpo", "deliberation", "01", "25-11", "41", "مندوب"),
    "dpo": ("dpo", "deliberation", "01", "25-11", "41", "مندوب"),
    "مندوب": ("dpo", "deliberation", "01", "25-11", "41"),
    # E-commerce & apps
    "delivery": ("e-commerce", "18-05", "app", "cnrc", "company", "startup", "data"),
    "livraison": ("e-commerce", "18-05", "app", "cnrc", "company", "startup", "data"),
    "توصيل": ("e-commerce", "18-05", "app", "cnrc", "company", "startup", "data"),
    "تطبيق": ("app", "startup", "e-commerce", "18-05", "data", "18-07"),
    "ecommerce": ("e-commerce", "18-05", "8", "9", ".dz", ".com.dz", "cnrc", "hosting"),
    "e-commerce": ("ecommerce", "18-05", "8", "9", ".dz", ".com.dz", "cnrc", "hosting"),
    "تجارة الكترونية": ("e-commerce", "18-05", "8", "9", ".dz", "cnrc", "توطين"),
    "موقع": ("website", "e-commerce", "18-05", ".dz", "hosting", "cnrc"),
    "دومين": (".dz", ".com.dz", "nic.dz", "cnrc", "18-05", "نطاق"),
    "نطاق": (".dz", ".com.dz", "nic.dz", "cnrc", "18-05"),
    # Taxes & auto-entrepreneur
    "مقاول ذاتي": ("auto-entrepreneur", "22-23", "anae", "ifu", "0.5%"),
    "autoentrepreneur": ("auto-entrepreneur", "22-23", "anae", "ifu", "0.5%"),
    "freelance": ("auto-entrepreneur", "22-23", "anae", "ifu"),
    "ضرائب": ("tax", "ibs", "tva", "vat", "ifu", "g50", "dgi"),
    "ضرايب": ("tax", "ibs", "tva", "vat", "ifu", "g50", "dgi"),
    "ضريبة": ("tax", "ibs", "tva", "vat", "ifu", "g50", "dgi"),
    "ضريبه": ("tax", "ibs", "tva", "vat", "ifu", "g50", "dgi"),
    "impots": ("tax", "ibs", "tva", "vat", "ifu", "g50", "dgi"),
    "ضمان": ("casnos", "cnas", "social", "security"),
    "عمال": ("cnas", "employees", "hire", "250"),
    "توظيف": ("cnas", "employees", "hire"),
    "hire": ("cnas", "employees", "social", "security"),
    "employees": ("cnas", "employees", "250", "social", "security"),
    "cnas": ("cnas", "casnos", "social", "security", "employees"),
    "casnos": ("casnos", "cnas", "social", "security", "manager"),
}


def tokenize(text: str, expand: bool = False) -> list[str]:
    """Tokenize multilingual text with Arabic normalization, light stemming, and concept expansion."""
    norm = normalize_arabic_and_latin(text)
    raw_tokens = re.findall(r"[\w\.\-]+", norm)
    tokens: list[str] = []

    for tok in raw_tokens:
        cleaned = tok.strip("._-")
        if not cleaned or len(cleaned) == 1:
            continue
        tokens.append(cleaned)
        stems = light_arabic_stems(cleaned)
        tokens.extend(stems)

        if expand:
            if cleaned in SYNONYM_EXPANSIONS:
                tokens.extend(SYNONYM_EXPANSIONS[cleaned])
            for stem in stems:
                if stem in SYNONYM_EXPANSIONS:
                    tokens.extend(SYNONYM_EXPANSIONS[stem])

    if expand:
        for phrase, additions in SYNONYM_EXPANSIONS.items():
            if " " in phrase and normalize_arabic_and_latin(phrase) in norm:
                tokens.extend(additions)
    return tokens


@dataclass(frozen=True)
class RetrievalResult:
    """A retrieved chunk and its relevance score."""

    chunk: LegalChunk
    score: float
    matched_subquery: str = ""


DOMAIN_REPRESENTATIVE_QUERIES: dict[str, str] = {
    "startup_labels": "startup label 20-254 25-311 scale-up innovative project",
    "company_creation": "company creation EURL SARL SAS 22-09 22-18 CNRC foreign ownership",
    "data_protection": "personal data 18-07 25-11 ANPDP cross-border transfer 44 45",
    "ecommerce_digital": "e-commerce 18-05 local hosting .com.dz CNRC",
    "taxes_social_autoentrepreneur": "IBS TVA IFU CNAS CASNOS auto-entrepreneur 22-23",
}


class LegalRetriever:
    """Hybrid BM25 + char_wb TF-IDF + legal-citation booster with multi-subquery support."""

    def __init__(self, chunks: list[LegalChunk]) -> None:
        self.chunks = chunks
        self._doc_tokens: list[list[str]] = []
        self._doc_freqs: list[Counter[str]] = []
        self._idf: dict[str, float] = {}
        self._avg_len: float = 1.0
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None
        self._build_index()

    def _build_index(self) -> None:
        df: Counter[str] = Counter()
        total_len = 0
        norm_texts: list[str] = []

        for chunk in self.chunks:
            weighted_text = " ".join(
                [
                    chunk.title,
                    chunk.title,
                    chunk.section,
                    chunk.section,
                    " ".join(chunk.legal_texts),
                    " ".join(chunk.legal_texts),
                    chunk.content,
                ]
            )
            norm_texts.append(normalize_arabic_and_latin(weighted_text))
            tokens = tokenize(weighted_text, expand=False)
            freqs = Counter(tokens)
            self._doc_tokens.append(tokens)
            self._doc_freqs.append(freqs)
            total_len += len(tokens)
            for term in freqs:
                df[term] += 1

        n_docs = max(len(self.chunks), 1)
        self._avg_len = total_len / n_docs if total_len else 1.0
        self._idf = {
            term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

        # Optional dense char n-gram TF-IDF similarity for Arabic/French morphological robustness.
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore

            if norm_texts:
                self._tfidf_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
                self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(norm_texts)
        except Exception:
            self._tfidf_vectorizer = None
            self._tfidf_matrix = None

    def _score_query(self, query: str) -> list[tuple[int, float]]:
        q_tokens = tokenize(query, expand=True)
        if not q_tokens:
            return []

        q_counts = Counter(q_tokens)
        query_laws, query_articles = extract_legal_references(query)
        k1 = 1.4
        b = 0.7

        char_sims = None
        if self._tfidf_vectorizer is not None and self._tfidf_matrix is not None:
            q_vec = self._tfidf_vectorizer.transform([normalize_arabic_and_latin(query)])
            char_sims = (self._tfidf_matrix @ q_vec.T).toarray().ravel()

        scored: list[tuple[int, float]] = []
        for idx, chunk in enumerate(self.chunks):
            freqs = self._doc_freqs[idx]
            doc_len = max(len(self._doc_tokens[idx]), 1)
            bm25 = 0.0
            for term, q_weight in q_counts.items():
                tf = freqs.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf.get(term, 0.0)
                denom = tf + k1 * (1.0 - b + b * (doc_len / self._avg_len))
                bm25 += idf * ((tf * (k1 + 1.0)) / denom) * min(q_weight, 2)

            char_boost = float(char_sims[idx]) * 4.5 if char_sims is not None else 0.0
            score = bm25 + char_boost

            chunk_haystack = f"{chunk.section} {' '.join(chunk.legal_texts)} {chunk.content}"
            chunk_laws, chunk_articles = extract_legal_references(chunk_haystack)
            for law in query_laws:
                if law in chunk_laws or law in chunk_haystack:
                    score += 5.0
            for art in query_articles:
                if art in chunk_articles:
                    score += 3.0

            if score > 0.2:
                scored.append((idx, round(score, 4)))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored

    def retrieve(self, query: str, top_k: int = 6) -> list[RetrievalResult]:
        """Single-query retrieval with cross-domain diversity."""
        scored = self._score_query(query)
        if not scored:
            return []

        selected: list[RetrievalResult] = []
        per_doc_count: Counter[str] = Counter()
        for idx, score in scored:
            if len(selected) >= top_k:
                break
            chunk = self.chunks[idx]
            if per_doc_count[chunk.doc_id] < 2:
                selected.append(RetrievalResult(chunk=chunk, score=score, matched_subquery=query))
                per_doc_count[chunk.doc_id] += 1

        if len(selected) < top_k:
            seen_ids = {r.chunk.chunk_id for r in selected}
            for idx, score in scored:
                chunk = self.chunks[idx]
                if chunk.chunk_id not in seen_ids:
                    selected.append(RetrievalResult(chunk=chunk, score=score, matched_subquery=query))
                if len(selected) >= top_k:
                    break
        return selected

    def retrieve_plan(self, plan: QueryPlan, top_k: int = 8) -> list[RetrievalResult]:
        """Retrieve balanced evidence across every sub-question and detected legal domain."""
        if not plan.is_complex:
            return self.retrieve(plan.original_query, top_k=top_k)

        merged: dict[str, RetrievalResult] = {}
        per_sub_k = max(3, top_k // max(len(plan.sub_queries), 1) + 1)

        # 1. Retrieve dedicated evidence for each decomposed sub-question
        for sub in plan.sub_queries:
            for idx, score in self._score_query(sub.text)[:per_sub_k]:
                chunk = self.chunks[idx]
                existing = merged.get(chunk.chunk_id)
                if existing is None or score > existing.score:
                    merged[chunk.chunk_id] = RetrievalResult(
                        chunk=chunk,
                        score=score,
                        matched_subquery=sub.text,
                    )

        # 2. Ensure every detected domain in the plan is represented
        domain_hits = {r.chunk.doc_id for r in merged.values()}
        for domain in plan.all_domains:
            if domain not in domain_hits:
                rep_query = DOMAIN_REPRESENTATIVE_QUERIES.get(domain, domain)
                for idx, score in self._score_query(rep_query)[:2]:
                    chunk = self.chunks[idx]
                    if chunk.chunk_id not in merged:
                        merged[chunk.chunk_id] = RetrievalResult(
                            chunk=chunk,
                            score=score,
                            matched_subquery=domain,
                        )

        # 3. Also run full-query retrieval to catch global synergy & custom user documents
        for idx, score in self._score_query(plan.original_query)[:top_k]:
            chunk = self.chunks[idx]
            if chunk.chunk_id not in merged:
                merged[chunk.chunk_id] = RetrievalResult(
                    chunk=chunk,
                    score=score,
                    matched_subquery=plan.original_query,
                )

        # Guarantee at least 1 top chunk from every detected domain before filling remaining slots by score
        ranked = sorted(merged.values(), key=lambda r: r.score, reverse=True)
        final_results: list[RetrievalResult] = []
        seen: set[str] = set()
        per_doc: Counter[str] = Counter()

        for domain in plan.all_domains:
            for res in ranked:
                if res.chunk.doc_id == domain and res.chunk.chunk_id not in seen:
                    final_results.append(res)
                    seen.add(res.chunk.chunk_id)
                    per_doc[res.chunk.doc_id] += 1
                    break

        for res in ranked:
            if len(final_results) >= top_k:
                break
            if res.chunk.chunk_id in seen:
                continue
            if per_doc[res.chunk.doc_id] < 2:
                final_results.append(res)
                seen.add(res.chunk.chunk_id)
                per_doc[res.chunk.doc_id] += 1

        if len(final_results) < top_k:
            for res in ranked:
                if res.chunk.chunk_id not in seen:
                    final_results.append(res)
                    seen.add(res.chunk.chunk_id)
                if len(final_results) >= top_k:
                    break
        return final_results
