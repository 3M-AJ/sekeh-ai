import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return int(raw)


def _env_optional_int(name: str):
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return float(raw)


class Config:
    # =========================
    # Flask
    # =========================
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-secret-key-change-me"

    # =========================
    # Database
    # =========================
    # SQLAlchemy 2.1 maps bare "postgresql://" to psycopg3. This project uses
    # psycopg2, so normalize the URL when no driver is specified.
    _database_url = os.getenv("DATABASE_URL") or ""
    if _database_url.startswith("postgresql://"):
        _database_url = "postgresql+psycopg2://" + _database_url[len("postgresql://") :]
    elif _database_url.startswith("postgres://"):
        _database_url = "postgresql+psycopg2://" + _database_url[len("postgres://") :]
    SQLALCHEMY_DATABASE_URI = _database_url or "sqlite:///sekeh_local.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # The remote PostgreSQL server may close idle connections. Validate a
    # pooled connection before using it and recycle connections periodically.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # =========================
    # JWT
    # =========================
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or "dev-jwt-secret-change-me"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=_env_int("JWT_ACCESS_MINUTES", 60)
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=_env_int("JWT_REFRESH_DAYS", 7)
    )

    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    # =========================
    # Google OAuth (Gmail Login)
    # =========================
    GOOGLE_CLIENT_ID = (os.getenv("GOOGLE_CLIENT_ID") or "").strip()

    # =========================
    # Phone OTP Authentication
    # =========================
    OTP_PROVIDER = (os.getenv("OTP_PROVIDER") or "terminal").strip().lower()
    OTP_CODE_LENGTH = _env_int("OTP_CODE_LENGTH", 6)
    OTP_TTL_SECONDS = _env_int("OTP_TTL_SECONDS", 120)
    OTP_RESEND_COOLDOWN_SECONDS = _env_int("OTP_RESEND_COOLDOWN_SECONDS", 60)
    OTP_MAX_ATTEMPTS = _env_int("OTP_MAX_ATTEMPTS", 5)
    ADMIN_PHONE_NUMBERS = [
        p.strip()
        for p in (os.getenv("ADMIN_PHONE_NUMBERS", "09304339483") or "").split(",")
        if p.strip()
    ]

    # =========================
    # OpenAI-compatible Chat LLM
    # =========================
    LLM_BASE_URL = os.getenv("LLM_BASE_URL")
    LLM_CHAT_ENDPOINT = os.getenv("LLM_CHAT_ENDPOINT") or "/v1/chat/completions"
    LLM_API_KEY = os.getenv("LLM_API_KEY")
    LLM_MODEL = os.getenv("LLM_MODEL")

    # Generation settings
    LLM_TEMPERATURE = _env_float("LLM_TEMPERATURE", 0.3)
    LLM_MAX_TOKENS = _env_int("LLM_MAX_TOKENS", 1200)
    LLM_TIMEOUT = _env_int("LLM_TIMEOUT", 60)

    @classmethod
    def llm_chat_url(cls) -> str:
        """
        Full URL for chat completions endpoint.
        Example: https://api.b.ai/v1/chat/completions
        """
        base = (cls.LLM_BASE_URL or "").rstrip("/")
        endpoint = (cls.LLM_CHAT_ENDPOINT or "").strip()
        if not endpoint.startswith("/"):
            endpoint = "/" + endpoint
        return base + endpoint

    # =========================
    # Embedding (Qom)
    # =========================
    EMBED_BASE_URL = os.getenv("EMBED_BASE_URL")
    EMBED_MODEL = os.getenv("EMBED_MODEL") or "bge-m3"
    EMBED_EXPECTED_DIM = _env_int("EMBED_EXPECTED_DIM", 1024)
    EMBED_TIMEOUT = _env_int("EMBED_TIMEOUT", 30)

    # =========================
    # Independent Modes, Billing, Limits
    # =========================
    # BILLING_MODE must be explicitly "disabled" (free dev/test mode) or
    # "enabled" (requires JOB_SEARCH_COST_COINS > 0). Leaving it unset returns
    # a configuration error on paid job search rather than silently running free.
    BILLING_MODE = (os.getenv("BILLING_MODE") or "disabled").strip().lower()
    JOB_SEARCH_COST_COINS = _env_optional_int("JOB_SEARCH_COST_COINS")
    BILLING_PRICE_VERSION = os.getenv("BILLING_PRICE_VERSION") or "v1"
    RESERVATION_TTL_SECONDS = _env_int("RESERVATION_TTL_SECONDS", 300)

    # Mock interview defaults
    INTERVIEW_MAX_MAIN_QUESTIONS = _env_int("INTERVIEW_MAX_MAIN_QUESTIONS", 5)
    INTERVIEW_MAX_FOLLOWUPS_PER_QUESTION = _env_int(
        "INTERVIEW_MAX_FOLLOWUPS_PER_QUESTION", 1
    )

    # Input length limits
    MAX_INPUT_CHARS = _env_int("MAX_INPUT_CHARS", 12000)
    MAX_RESUME_TEXT_CHARS = _env_int("MAX_RESUME_TEXT_CHARS", 12000)
    MAX_MANUAL_JOB_TITLE_CHARS = _env_int("MAX_MANUAL_JOB_TITLE_CHARS", 200)
    MAX_MANUAL_JOB_DESC_CHARS = _env_int("MAX_MANUAL_JOB_DESC_CHARS", 8000)

    # =========================
    # Resume Builder
    # =========================
    RESUME_BUILDER_MAX_INPUT_CHARS = _env_int("RESUME_BUILDER_MAX_INPUT_CHARS", 20000)
    RESUME_BUILDER_LLM_MAX_CHARS = _env_int("RESUME_BUILDER_LLM_MAX_CHARS", 12000)
    RESUME_BUILDER_MAX_QUESTIONS = _env_int("RESUME_BUILDER_MAX_QUESTIONS", 8)
    RESUME_BUILDER_SESSION_TTL_SECONDS = _env_int("RESUME_BUILDER_SESSION_TTL_SECONDS", 86400)
    RESUME_BUILDER_LLM_TIMEOUT = _env_int("RESUME_BUILDER_LLM_TIMEOUT", 150)
    RESUME_BUILDER_LLM_MAX_RETRIES = _env_int("RESUME_BUILDER_LLM_MAX_RETRIES", 2)
    RESUME_BUILDER_LLM_MAX_TOKENS = _env_int("RESUME_BUILDER_LLM_MAX_TOKENS", 3000)
    RESUME_FONT_PATH = (os.getenv("RESUME_FONT_PATH") or "").strip()

    # Explicit dev/test static mock flag (disabled by default)
    ALLOW_DEV_STATIC_MOCK = (
        os.getenv("ALLOW_DEV_STATIC_MOCK", "false").strip().lower() == "true"
    )
