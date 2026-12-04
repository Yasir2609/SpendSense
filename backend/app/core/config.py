"""Centralised application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project root (d:\SpendSense) and load .env if present.
BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Application settings sourced from environment variables."""

    APP_NAME: str = "SpendSense – Expense Claim Analyser"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./spendsense.db")
    API_BASE_URL: str = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

    # Primary LLM provider (initially Groq, switchable to Gemini via .env)
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "").strip()
    LLM_MODEL: str = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile").strip()

    # Optional backup LLM provider (e.g., Gemini when primary is Groq)
    BACKUP_LLM_PROVIDER: str = os.getenv("BACKUP_LLM_PROVIDER", "gemini").strip().lower()
    BACKUP_LLM_API_KEY: str = os.getenv("BACKUP_LLM_API_KEY", "").strip()
    BACKUP_LLM_MODEL: str = os.getenv("BACKUP_LLM_MODEL", "gemini-2.5-flash").strip()

    LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "30"))


settings = Settings()
