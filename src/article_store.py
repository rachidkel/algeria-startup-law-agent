"""SQLite FTS5 article-level legal database for exact law/article lookup and full-text search."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .arabic_nlp import expand_article_ids, extract_legal_references, normalize_arabic_and_latin
from .config import ARTICLES_PATH, DB_PATH
from .query_planner import detect_domains
from .retriever import tokenize

DOMAIN_LAW_MAP: dict[str, set[str]] = {
    "startup_labels": {"20-254", "25-311", "22-09"},
    "company_creation": {"22-09", "22-18", "15-20"},
    "data_protection": {"18-07", "25-11"},
    "ecommerce_digital": {"18-05", "18-04", "09-04"},
    "taxes_social_autoentrepreneur": {"22-23"},
    "crypto_assets": {"25-10"},
}


@dataclass(frozen=True)
class LegalArticle:
    """Structured individual legal article record."""

    law_code: str
    law_name: str
    law_name_ar: str
    article: str
    title_en: str
    title_ar: str
    body_ar: str
    body_en: str
    portal: str


class ArticleStore:
    """SQLite FTS5 store indexing structured Algerian legal articles."""

    def __init__(self, articles_path: Path = ARTICLES_PATH, db_path: Path = DB_PATH) -> None:
        self.articles_path = articles_path
        self.db_path = db_path
        self._articles: list[LegalArticle] = []
        self._build_db()

    def _build_db(self) -> None:
        if not self.articles_path.exists():
            return
        raw = json.loads(self.articles_path.read_text(encoding="utf-8"))
        self._articles = [LegalArticle(**item) for item in raw]

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DROP TABLE IF EXISTS articles")
            conn.execute("DROP TABLE IF EXISTS articles_fts")
            conn.execute(
                """
                CREATE TABLE articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    law_code TEXT NOT NULL,
                    law_name TEXT NOT NULL,
                    law_name_ar TEXT NOT NULL,
                    article TEXT NOT NULL,
                    title_en TEXT NOT NULL,
                    title_ar TEXT NOT NULL,
                    body_ar TEXT NOT NULL,
                    body_en TEXT NOT NULL,
                    portal TEXT NOT NULL,
                    norm_blob TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE articles_fts USING fts5(
                    law_code, article, norm_blob, content='articles', content_rowid='id'
                )
                """
            )
            for art in self._articles:
                blob = normalize_arabic_and_latin(
                    f"{art.law_code} {art.article} {art.law_name} {art.law_name_ar} "
                    f"{art.title_en} {art.title_ar} {art.body_en} {art.body_ar}"
                )
                cur = conn.execute(
                    """
                    INSERT INTO articles (
                        law_code, law_name, law_name_ar, article,
                        title_en, title_ar, body_ar, body_en, portal, norm_blob
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        art.law_code,
                        art.law_name,
                        art.law_name_ar,
                        art.article,
                        art.title_en,
                        art.title_ar,
                        art.body_ar,
                        art.body_en,
                        art.portal,
                        blob,
                    ),
                )
                conn.execute(
                    "INSERT INTO articles_fts (rowid, law_code, article, norm_blob) VALUES (?, ?, ?, ?)",
                    (cur.lastrowid, art.law_code, art.article, blob),
                )
            conn.commit()

    def all_articles(self) -> list[LegalArticle]:
        """Return all indexed structured legal articles."""
        return list(self._articles)

    @staticmethod
    def _law_matches(record_law: str, query_laws: set[str]) -> bool:
        if record_law in query_laws:
            return True
        # Articles inserted by Law 25-11 are part of Law 18-07 as amended, so a
        # query citing Law 18-07 may legitimately resolve to a 25-11 record.
        return record_law == "25-11" and "18-07" in query_laws

    def lookup_exact(self, query: str) -> list[LegalArticle]:
        """Return articles matching explicit law codes and/or article numbers in a query.

        Law and article are matched together (``Law 18-07, Art. 38`` never resolves
        to a Law 18-05 Article 38 record). Ranges stored or queried as ``12-13`` /
        ``10 à 12`` are expanded and compared canonically, including bis/ter and
        Arabic ``مكرر`` forms.
        """
        laws, articles = extract_legal_references(query)
        if not laws and not articles:
            return []

        query_ids = expand_article_ids(articles)
        matches: list[LegalArticle] = []
        for art in self._articles:
            record_ids = expand_article_ids([art.article])
            law_hit = self._law_matches(art.law_code, laws)
            art_hit = bool(record_ids & query_ids)

            if (laws and articles and law_hit and art_hit) or (not laws and art_hit) or (laws and not articles and law_hit):
                matches.append(art)

        return matches[:30]

    def search_fts(self, query: str, limit: int = 4) -> list[LegalArticle]:
        """Run domain-aware expanded multilingual FTS5 search over structured articles."""
        if not self._articles or not self.db_path.exists():
            return []
        expanded = tokenize(query, expand=True)
        unique_tokens = list(dict.fromkeys(t for t in expanded if len(t) >= 2 and t.isalnum()))
        if not unique_tokens:
            return []

        domains = detect_domains(query)
        allowed_laws: set[str] = set()
        for d in domains:
            allowed_laws |= DOMAIN_LAW_MAP.get(d, set())

        fts_expr = " OR ".join(f'"{t}"' for t in unique_tokens[:14])
        try:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    """
                    SELECT a.law_code, a.law_name, a.law_name_ar, a.article,
                           a.title_en, a.title_ar, a.body_ar, a.body_en, a.portal
                    FROM articles_fts f
                    JOIN articles a ON a.id = f.rowid
                    WHERE articles_fts MATCH ?
                    ORDER BY bm25(articles_fts)
                    LIMIT 30
                    """,
                    (fts_expr,),
                ).fetchall()
            articles = [LegalArticle(*row) for row in rows]
            if allowed_laws:
                # Prefer articles whose law_code is in allowed_laws and matches query language/terms
                filtered = [a for a in articles if a.law_code in allowed_laws]
                if filtered:
                    return filtered[:limit]
            return articles[:limit]
        except sqlite3.Error:
            return []
