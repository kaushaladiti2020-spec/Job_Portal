import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///smart_job_seekers.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Allow multipart boundaries around a 5 MiB file; the upload service checks file bytes itself.
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024 + 64 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    OPENAI_API_URL = os.getenv("OPENAI_API_URL", "")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("AI_CREDITS_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "openai/gpt-6-luna")
    OPENAI_GRADING_MODEL = os.getenv("OPENAI_GRADING_MODEL", "openai/gpt-6.1-terra")
    OPENAI_TIMEOUT = int(os.getenv("OPENAI_TIMEOUT", "25"))
