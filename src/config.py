"""Configuration for the Algeria Startup & Data Law Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"
PDF_DIR = KNOWLEDGE_DIR / "pdfs"
CUSTOM_DIR = KNOWLEDGE_DIR / "custom"
MANIFEST_PATH = KNOWLEDGE_DIR / "manifest.json"
ARTICLES_PATH = KNOWLEDGE_DIR / "articles.json"
DB_PATH = KNOWLEDGE_DIR / "legal_index.db"
SYSTEM_PROMPT_PATH = BASE_DIR / "prompts" / "system_prompt.md"


def _load_dotenv_file(env_path: Path) -> None:
    """Load simple KEY=VALUE lines from .env without requiring external packages."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_file(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Runtime settings resolved from environment variables."""

    provider: str = os.getenv("LLM_PROVIDER", "auto").lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    top_k: int = int(os.getenv("RETRIEVER_TOP_K", "6"))
    web_host: str = os.getenv("WEB_HOST", "127.0.0.1")
    web_port: int = int(os.getenv("WEB_PORT", "8000"))
    admin_token: str = os.getenv("LEXDZ_ADMIN_TOKEN", "")
    rate_limit_ask_per_minute: int = int(os.getenv("RATE_LIMIT_ASK_PER_MINUTE", "30"))
    rate_limit_ingest_per_minute: int = int(os.getenv("RATE_LIMIT_INGEST_PER_MINUTE", "10"))
    answer_cache_ttl_seconds: int = int(os.getenv("ANSWER_CACHE_TTL_SECONDS", "600"))

    def active_provider(self) -> str:
        """Resolve which provider should handle generation."""
        if self.provider != "auto":
            return self.provider
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        return "offline"
