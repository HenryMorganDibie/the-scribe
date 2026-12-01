"""
Application configuration.

Supports the same DATABASE_URL across environments without code changes:

- Local development (docker-compose Postgres):
  postgresql+asyncpg://scribe:scribe@localhost:5432/thescribe
- Railway / Supabase / any managed Postgres — typically provided as
  "postgresql://..." without a driver suffix.

normalize_db_url() rewrites whatever scheme is provided to use asyncpg, which
is the only driver this app needs (including for Alembic migrations — see
alembic/env.py).
"""
from functools import cached_property
from typing import List
import json
import sys

from pydantic_settings import BaseSettings
from pydantic import field_validator, ConfigDict


def normalize_db_url(url: str) -> str:
    """
    Normalize a Postgres URL to use the asyncpg driver, regardless of the
    scheme it was provided with.

    Handles the schemes commonly seen across platforms:
    - "postgres://"            (Heroku/Railway legacy)
    - "postgresql://"          (standard, e.g. Supabase)
    - "postgresql+asyncpg://"  (already correct — passed through)
    """
    if "://" not in url:
        return url

    scheme, rest = url.split("://", 1)
    base_scheme = scheme.split("+")[0]
    if base_scheme == "postgres":
        base_scheme = "postgresql"

    return f"{base_scheme}+asyncpg://{rest}"


class Settings(BaseSettings):
    # ── Database ──────────────────────────────────────────────
    # A single DATABASE_URL is sufficient. Any Postgres scheme works
    # (postgres://, postgresql://, postgresql+asyncpg://) — it's normalized
    # to asyncpg automatically via async_database_url below. This means the
    # same .env structure works for local Docker Postgres, Supabase, and
    # Railway's injected DATABASE_URL without modification.
    DATABASE_URL: str

    # ── Supabase (optional) ──────────────────────────────────────
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""

    # ── LLM provider ──────────────────────────────────────────────
    # "rotate" (default): rotates across local/free-cloud Ollama models,
    #     then Groq's free tier, then Anthropic as a last-resort fallback —
    #     tries each in order, skips anything currently rate-limited/failing,
    #     fails over silently. Costs nothing until it actually has to reach
    #     Anthropic.
    # "anthropic" / "groq": pin to exactly one provider, no rotation — for
    #     guaranteed-consistent output (e.g. a final manuscript export) or
    #     to isolate one provider while debugging.
    LLM_PROVIDER: str = "rotate"

    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-opus-5-5"
    # Claude thinks before answering (always on for current models) and that
    # thinking counts toward max_tokens: this headroom is added to every reply
    # budget so drafts aren't cut short. Unused tokens aren't billed.
    ANTHROPIC_EFFORT: str = "medium"  # low | medium | high | xhigh | max
    ANTHROPIC_THINKING_HEADROOM_TOKENS: int = 8000
    # No text streams until thinking finishes, so allow longer than other providers.
    ANTHROPIC_FIRST_CHUNK_TIMEOUT_SECONDS: float = 120.0

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Local Ollama server used by the "rotate" pool (see services/ai/ollama_pool.py).
    # Safe to leave enabled on hosts with no Ollama running — discovery just
    # fails fast and the router moves on to Groq/Anthropic.
    OLLAMA_ENABLED: bool = True
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Ollama's direct cloud API (https://ollama.com/api) — no local daemon
    # needed, so this is what lets "rotate" reach Ollama models from a
    # server like Render that has no Ollama installed. Only used if set;
    # generate a key at https://ollama.com/settings/keys.
    OLLAMA_API_KEY: str = ""
    OLLAMA_CLOUD_MODEL: str = "gpt-oss:120b"

    # Failover timing. A provider that hasn't produced its first chunk within
    # LLM_FIRST_CHUNK_TIMEOUT_SECONDS is skipped for the next one; an Ollama
    # stream that goes silent for LLM_STREAM_READ_TIMEOUT_SECONDS is aborted.
    LLM_FIRST_CHUNK_TIMEOUT_SECONDS: float = 45.0
    LLM_STREAM_READ_TIMEOUT_SECONDS: float = 90.0

    # Google Sign-In uses a public OAuth web-client ID in the browser. The
    # backend verifies that every returned ID token was issued for this ID.
    GOOGLE_CLIENT_ID: str = ""

    # ── Auth ──────────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    # Browser sessions are server-managed cookies. A short bearer token is
    # retained only for backwards-compatible API clients, never for the web UI.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    SESSION_EXPIRE_MINUTES: int = 10080  # 7 days
    SESSION_COOKIE_NAME: str = "scribe_session"
    SESSION_COOKIE_SECURE: bool = False

    # Abuse protection. These limits are deliberately conservative for a
    # public launch and can be raised from deployment environment variables.
    AUTH_RATE_LIMIT_ATTEMPTS: int = 5
    AUTH_RATE_LIMIT_WINDOW_MINUTES: int = 15
    SIGNUP_RATE_LIMIT_ATTEMPTS: int = 5
    SIGNUP_RATE_LIMIT_WINDOW_MINUTES: int = 60
    AI_DAILY_REQUEST_LIMIT: int = 50
    # How many proxies in front of the app append to X-Forwarded-For (see
    # rate_limits._client_ip). 0 = none; Vercel rewrite → Render = 2.
    TRUSTED_PROXY_HOPS: int = 0
    SERMON_DAILY_UPLOAD_LIMIT: int = 10
    MAX_UPLOAD_BYTES: int = 25 * 1024 * 1024
    MAX_PASTED_TEXT_CHARS: int = 200_000

    # ── Transactional email (password reset) ──────────────────────
    # Sent through Resend's HTTP API (https://resend.com). With no key set,
    # emails are written to the log instead — fine locally, not in production.
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "The Scribe <no-reply@example.com>"
    # Public URL of the web app, used to build links inside emails,
    # e.g. https://thescribe.app (no trailing slash).
    FRONTEND_URL: str = "http://localhost:5173"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 60
    PASSWORD_RESET_RATE_LIMIT_ATTEMPTS: int = 5
    PASSWORD_RESET_RATE_LIMIT_WINDOW_MINUTES: int = 60
    DATA_EXPORT_DAILY_LIMIT: int = 5

    # ── Background jobs / embeddings ────────────────────────────
    # Background work is queued in the Postgres `jobs` table and run by an
    # in-process runner (app/services/jobs.py). Turn the runner off for a
    # process that should only serve requests.
    JOBS_RUNNER_ENABLED: bool = True
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # ── App ───────────────────────────────────────────────────────
    ENVIRONMENT: str = "development"
    CORS_ORIGINS: str = '["http://localhost:5173", "https://the-scribe-ebon.vercel.app"]'
    # Keep this empty in production unless a specific, trusted preview origin
    # must be added. A broad Vercel wildcard turns every similarly-named Vercel
    # deployment into an allowed browser origin.
    CORS_ORIGIN_REGEX: str = ""
    PORT: int = 8000

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _validate_cors(cls, v: str) -> str:
        try:
            parsed = json.loads(v)
            if not isinstance(parsed, list):
                raise ValueError
        except (json.JSONDecodeError, ValueError):
            raise ValueError(
                f'CORS_ORIGINS must be a JSON array string, e.g. \'["http://localhost:5173"]\'. Got: {v!r}'
            )
        return v

    @property
    def cors_origins_list(self) -> List[str]:
        return json.loads(self.CORS_ORIGINS)

    @cached_property
    def async_database_url(self) -> str:
        """Always returns an asyncpg-driver URL, regardless of input scheme."""
        return normalize_db_url(self.DATABASE_URL)

    def validate_for_startup(self) -> None:
        """
        Fail fast with a clear message if required config is missing for the
        active LLM provider. Called once at app startup.
        """
        problems = []

        if self.LLM_PROVIDER == "anthropic" and not self.ANTHROPIC_API_KEY:
            problems.append(
                "LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set."
            )
        elif self.LLM_PROVIDER == "groq" and not self.GROQ_API_KEY:
            problems.append(
                "LLM_PROVIDER=groq but GROQ_API_KEY is not set."
            )
        elif self.LLM_PROVIDER == "rotate":
            if not self.GROQ_API_KEY and not self.ANTHROPIC_API_KEY and not self.OLLAMA_ENABLED:
                problems.append(
                    "LLM_PROVIDER=rotate but no provider is configured — set GROQ_API_KEY "
                    "and/or ANTHROPIC_API_KEY, or leave OLLAMA_ENABLED=true with a local "
                    "Ollama server running."
                )
        elif self.LLM_PROVIDER not in ("anthropic", "groq", "rotate"):
            problems.append(
                f'LLM_PROVIDER must be "rotate", "anthropic", or "groq", got {self.LLM_PROVIDER!r}.'
            )

        if self.ENVIRONMENT == "production":
            if self.SECRET_KEY == "change-me-in-production" or len(self.SECRET_KEY) < 32:
                problems.append(
                    "SECRET_KEY must be a unique random value of at least 32 characters in production."
                )
            if not self.SESSION_COOKIE_SECURE:
                problems.append(
                    "SESSION_COOKIE_SECURE must be true in production."
                )

        if self.ENVIRONMENT == "production":
            # Not fatal (the app still serves existing users), but password
            # reset is broken until these are set — make it loud in the logs.
            if not self.RESEND_API_KEY:
                print("[CONFIG WARNING] RESEND_API_KEY is not set: password reset emails will not be sent.", flush=True)
            if self.FRONTEND_URL.startswith("http://localhost"):
                print("[CONFIG WARNING] FRONTEND_URL is still localhost: links in emails will be wrong.", flush=True)

        if problems:
            for p in problems:
                print(f"[CONFIG ERROR] {p}", file=sys.stderr)
                print(f"[CONFIG ERROR] {p}", file=sys.stdout)  # also stdout — some log
                # collectors (Railway included) separate streams differently;
                # printing to both guarantees this is visible regardless of
                # which stream a platform surfaces by default.
            if self.ENVIRONMENT == "production":
                joined = " | ".join(problems)
                print(f"[CONFIG ERROR] Refusing to start: {joined}", file=sys.stdout)
                raise RuntimeError(
                    "Invalid configuration for production startup: " + joined
                )

    model_config = ConfigDict(env_file=".env", extra="ignore")


settings = Settings()
