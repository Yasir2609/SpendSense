"""Centralised application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project root (d:\SpendSense) and load .env if present.
BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


def _resolve_database_url() -> str:
    """Resolve relative sqlite:///./ paths against the project root."""
    raw_url = os.getenv("DATABASE_URL", "sqlite:///./spendsense.db").strip()
    if not raw_url:
        raw_url = "sqlite:///./spendsense.db"
    if raw_url.startswith("sqlite:///./"):
        rel_path = raw_url.removeprefix("sqlite:///./")
        return f"sqlite:///{(BASE_DIR / rel_path).as_posix()}"
    return raw_url


def _parse_timeout_seconds() -> int:
    """Parse LLM timeout seconds safely even when env value is blank."""
    raw_value = (os.getenv("LLM_TIMEOUT_SECONDS") or "30").strip()
    try:
        parsed = int(raw_value)
        return parsed if parsed > 0 else 30
    except ValueError:
        return 30


def _resolve_provider_key(provider: str, primary_var: str) -> str:
    """Read explicit key var or fall back to provider-specific key vars in .env."""
    explicit = os.getenv(primary_var, "").strip()
    if explicit:
        return explicit
    if provider == "groq":
        return os.getenv("GROQ_API_KEY", "").strip()
    if provider == "gemini":
        return (
            os.getenv("GEMINI_API_KEY", "").strip()
            or os.getenv("GOOGLE_API_KEY", "").strip()
        )
    return ""


class Settings:
    """Application settings sourced from environment variables."""

    APP_NAME: str = "SpendSense – Expense Claim Analyser"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = _resolve_database_url()
    API_BASE_URL: str = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

    # Primary LLM provider (initially Groq, switchable to Gemini via .env)
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    LLM_API_KEY: str = _resolve_provider_key(LLM_PROVIDER, "LLM_API_KEY")
    LLM_MODEL: str = (os.getenv("LLM_MODEL") or "qwen/qwen3.8-27b").strip()

    # Optional backup LLM provider (e.g., Gemini when primary is Groq)
    BACKUP_LLM_PROVIDER: str = os.getenv("BACKUP_LLM_PROVIDER", "gemini").strip().lower()
    BACKUP_LLM_API_KEY: str = _resolve_provider_key(
        BACKUP_LLM_PROVIDER,
        "BACKUP_LLM_API_KEY",
    )
    BACKUP_LLM_MODEL: str = os.getenv("BACKUP_LLM_MODEL", "gemini-2.5-flash").strip()

    LLM_TIMEOUT_SECONDS: int = _parse_timeout_seconds()


settings = Settings()
