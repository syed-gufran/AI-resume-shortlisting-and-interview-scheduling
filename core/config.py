"""
Central configuration.

Reads everything from environment variables (.env file) with safe,
demo-friendly defaults. This is the ONE place to look for settings.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the project root (the folder above /core).
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    ROOT = ROOT

    # ---- Paths ----
    DB_DIR = ROOT / "data" / "db"
    DB_FILE = DB_DIR / "candidates.sqlite"
    UPLOAD_DIR = ROOT / "data" / "uploads"
    CALENDAR_DIR = ROOT / "data" / "calendar"
    SAMPLE_DIR = ROOT / "data" / "sample-resumes"
    JOB_DESC_FILE = ROOT / "data" / "job-description.md"
    SCHEMA_FILE = ROOT / "core" / "schema.sql"
    LOG_FILE = ROOT / "data" / "app.log"

    # ---- AI ----
    AI_PROVIDER = os.getenv("AI_PROVIDER", "mock").lower()      # "anthropic" | "mock"
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    AI_MODEL = os.getenv("AI_MODEL", "claude-sonnet-5")
    AI_MAX_TOKENS = 2000

    # ---- Shortlisting thresholds (Step 7) ----
    SHORTLIST_THRESHOLD = _int("SHORTLIST_THRESHOLD", 80)
    REVIEW_THRESHOLD = _int("REVIEW_THRESHOLD", 60)

    # ---- Email (Step 8) ----
    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "console").lower()  # "smtp" | "console"
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = _int("SMTP_PORT", 587)
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASS = os.getenv("SMTP_PASS", "")
    FROM_EMAIL = os.getenv("FROM_EMAIL", "Anthrasync HR <hr@anthrasync.example>")

    # ---- Inbox monitor (Step 1) ----
    IMAP_ENABLED = os.getenv("IMAP_ENABLED", "false").lower() == "true"
    IMAP_HOST = os.getenv("IMAP_HOST", "")
    IMAP_PORT = _int("IMAP_PORT", 993)
    IMAP_USER = os.getenv("IMAP_USER", "")
    IMAP_PASS = os.getenv("IMAP_PASS", "")

    # ---- Interview ----
    INTERVIEW_ORGANIZER_EMAIL = os.getenv("INTERVIEW_ORGANIZER_EMAIL", "hr@anthrasync.example")
    INTERVIEW_DURATION_MINUTES = _int("INTERVIEW_DURATION_MINUTES", 45)
    INTERVIEW_LEAD_DAYS = _int("INTERVIEW_LEAD_DAYS", 3)

    @classmethod
    def ensure_dirs(cls):
        for d in (cls.DB_DIR, cls.UPLOAD_DIR, cls.CALENDAR_DIR, cls.SAMPLE_DIR):
            d.mkdir(parents=True, exist_ok=True)


config = Config()
config.ensure_dirs()
