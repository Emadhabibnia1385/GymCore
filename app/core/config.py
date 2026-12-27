"""Application configuration.

All secrets and environment-specific values are read from `.env`
(see `.env.example`). Nothing is hardcoded anywhere else in the code.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def parse_owner_ids(raw: str) -> tuple[int, ...]:
    """Parse a comma/semicolon/space separated list of numeric IDs.

    Invalid fragments are ignored (never crash startup over a typo), and the
    result is de-duplicated while preserving order.
    """
    seen: dict[int, None] = {}
    for part in raw.replace(";", ",").replace(" ", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            seen.setdefault(int(part), None)
        except ValueError:
            continue
    return tuple(seen)


# What SECRET_KEY is until someone sets it; nothing may be opened with it.
DEFAULT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Application ---
    app_name: str = "GymCore"
    # Safe default bind: loopback only (bots use long polling, no public port).
    app_host: str = "127.0.0.1"
    app_port: int = 8815
    app_domain: str = ""
    app_base_url: str = ""
    # Many coaches on one installation: each at <name>.<this domain>, or at a domain of their
    # own. Empty: one coach, as ever. See docs/platform.md.
    platform_domain: str = ""
    # The installation's own panel is only the platform's: no gym in it, and its coaches and admins
    # run the platform. Needs PLATFORM_DOMAIN.
    platform_only: bool = False
    debug: bool = False
    log_level: str = "INFO"
    timezone: str = "Asia/Tehran"
    # Secret used for internal signing / idempotency salting.
    secret_key: str = DEFAULT_SECRET

    # --- Database ---
    # Production: postgresql+psycopg://user:pass@host:5432/gymcore
    # Development fallback: local SQLite file.
    database_url: str = "sqlite:///./gymcore.db"

    # --- File storage (plan attachments) ---
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 20

    # --- Telegram bot ---
    telegram_bot_token: str = ""
    telegram_owner_ids: str = ""
    telegram_bot_mode: str = "polling"
    telegram_api_base: str = "https://api.telegram.org"
    # The bots' usernames, for links into them. Empty: asked from the platform with the
    # token (services/bot_names.py).
    telegram_bot_username: str = ""
    bale_bot_username: str = ""
    # The key the coach's website sends its forms with; empty closes that API.
    site_api_key: str = ""
    # False only for plain-http local development.
    web_cookie_secure: bool = True
    # Local development only: a button that signs in as the first owner without
    # Telegram (the widget can't run on localhost). Never set on a server.
    web_dev_login: bool = False

    # --- Bale bot (Telegram-compatible Bot API) ---
    bale_bot_token: str = ""
    bale_owner_ids: str = ""
    bale_bot_mode: str = "polling"
    bale_api_base: str = "https://tapi.bale.ai"

    # --- Services a coach connects in the panel; their keys are in the database ---
    # A relay's address here serves a server in a country Google does not.
    gemini_base: str = "https://generativelanguage.googleapis.com"
    zarinpal_base: str = "https://payment.zarinpal.com"
    zibal_base: str = "https://gateway.zibal.ir"
    kavenegar_base: str = "https://api.kavenegar.com"
    smsir_base: str = "https://api.sms.ir"

    # --- Plan-order signup (opened when a client taps «سفارش برنامه») ---
    signup_url: str = ""

    # --- Automated reminders (background worker) ---
    reminders_enabled: bool = True
    reminder_interval_seconds: int = 6 * 60 * 60  # every 6 hours
    low_session_threshold: int = 2
    reminder_inactive_days: int = 10
    reminder_resend_days: int = 3

    @model_validator(mode="after")
    def _platform_needs_a_secret(self) -> "Settings":
        """The coaches' bot tokens are encrypted with it."""
        self.platform_domain = self.platform_domain.strip().lower().strip(".")
        if self.platform_domain and self.secret_key in ("", DEFAULT_SECRET):
            raise ValueError("PLATFORM_DOMAIN needs a SECRET_KEY of your own in .env")
        if self.platform_only and not self.platform_domain:
            raise ValueError("PLATFORM_ONLY needs PLATFORM_DOMAIN in .env")
        return self

    @property
    def telegram_owner_id_list(self) -> tuple[int, ...]:
        return parse_owner_ids(self.telegram_owner_ids)

    @property
    def bale_owner_id_list(self) -> tuple[int, ...]:
        return parse_owner_ids(self.bale_owner_ids)

    @property
    def is_sqlite(self) -> bool:
        """True for the local SQLite dev/test database.

        Schema is auto-created for SQLite; Postgres is managed by Alembic.
        """
        return self.database_url.startswith("sqlite")

    @property
    def max_upload_bytes(self) -> int:
        return max(self.max_upload_mb, 1) * 1024 * 1024

    @property
    def secret_values(self) -> tuple[str, ...]:
        """Secrets that must never appear in logs (see core.logging)."""
        return tuple(
            v
            for v in (
                self.telegram_bot_token, self.bale_bot_token, self.secret_key,
                self.site_api_key,
            )
            if v and v != DEFAULT_SECRET
        )


@lru_cache
def base_settings() -> Settings:
    """`.env` as it is, for what belongs to the whole installation: the database address, the
    log level, the platform's domain. Anything about a coach comes from `get_settings`."""
    return Settings()


def get_settings() -> Settings:
    """The settings of the coach the code is running for: `.env` when there is only one, and
    otherwise their own bots, address, upload folder and secret (core/tenancy.py)."""
    from app.core import tenancy  # it reads this module

    return tenancy.current().settings
