from __future__ import annotations

import os
import secrets
import logging
import warnings
from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("nexus.config")

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _generate_secret(length: int = 32) -> str:
    """Generate a cryptographically secure random secret."""
    return secrets.token_urlsafe(length)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Nexus Data"
    ENV: str = "development"
    DEBUG: bool = True

    # Default to PostgreSQL for Docker, fallback to SQLite for local dev
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'nexus.db'}")
    
    # SECURITY: No default secrets in production - must be explicitly set
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # Cookie settings (HttpOnly auth cookie + CSRF cookie)
    COOKIE_NAME: str = os.getenv("COOKIE_NAME", "nexus_token")
    CSRF_COOKIE_NAME: str = os.getenv("CSRF_COOKIE_NAME", "nexus_csrf")
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    COOKIE_SAMESITE: str = os.getenv("COOKIE_SAMESITE", "lax")  # lax | strict | none
    CSRF_ENABLED: bool = os.getenv("CSRF_ENABLED", "true").lower() == "true"
    CSRF_SECRET: str = os.getenv("CSRF_SECRET", "")

    # Backwards-compatible token field: JWT tokens may still be returned in the
    # login response body (e.g. for API clients). The cookie is the primary
    # transport for browser sessions.
    USE_COOKIE_AUTH: bool = os.getenv("USE_COOKIE_AUTH", "true").lower() == "true"

    STORAGE_PATH: str = os.getenv("STORAGE_PATH", str(BASE_DIR / "storage"))
    CACHE_PATH: str = os.getenv("CACHE_PATH", str(BASE_DIR / "cache"))
    EXPORT_PATH: str = os.getenv("EXPORT_PATH", str(BASE_DIR / "exports"))

    MAX_UPLOAD_MB: int = 200
    PASSWORD_MIN_LENGTH: int = 8

    AI_API_KEY: str | None = os.getenv("AI_API_KEY")
    AI_BASE_URL: str | None = os.getenv("AI_BASE_URL")
    AI_MODEL: str = os.getenv("AI_MODEL", "gpt-4o-mini")
    AI_ENABLED: bool = bool(os.getenv("AI_API_KEY") and os.getenv("AI_BASE_URL"))
    # Fase 2 (C7): when False (default), do NOT send raw cell values / top categories
    # to the external LLM; only numeric computed facts. Opt-in to share raw values.
    AI_ALLOW_RAW_VALUES: bool = os.getenv("AI_ALLOW_RAW_VALUES", "false").lower() == "true"

    WORKER_INLINE: bool = os.getenv("WORKER_INLINE", "true").lower() == "true"

    # NOTEBOOK EXECUTION SECURITY: server-side arbitrary Python in a restricted
    # subprocess is NOT a hard security sandbox. Disabled by default. Enable only
    # for trusted, single-tenant/self-hosted deployments after review. Never
    # expose to untrusted multi-tenant users. See SECURITY.md.
    NOTEBOOK_EXECUTION_ENABLED: bool = os.getenv("NOTEBOOK_EXECUTION_ENABLED", "false").lower() == "true"
    
    # SECURITY: CORS_ORIGINS must be explicitly configured in production
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_MAX: int = 200
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    AUDIT_ENABLED: bool = True

    # BETA OPERATIONAL CONTROLS (limited public beta)
    REGISTRATION_OPEN: bool = os.getenv("REGISTRATION_OPEN", "true").lower() == "true"
    # Comma-separated allowlist; when set, only these emails may register.
    BETA_ALLOWED_EMAILS: str = os.getenv("BETA_ALLOWED_EMAILS", "")
    # Optional cap on total users (0 = unlimited).
    MAX_USERS: int = int(os.getenv("MAX_USERS", "0") or 0)
    # Optional invite code required to register when registration is not open.
    BETA_INVITE_CODE: str = os.getenv("BETA_INVITE_CODE", "")
    # Contact/feedback channel surfaced to users.
    CONTACT_EMAIL: str = os.getenv("CONTACT_EMAIL", "")

    # Security headers
    CSP_ENABLED: bool = True

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def storage_dir(self) -> Path:
        return Path(self.STORAGE_PATH)

    @property
    def cache_dir(self) -> Path:
        return Path(self.CACHE_PATH)

    @property
    def export_dir(self) -> Path:
        path = Path(self.EXPORT_PATH)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def ensure_dirs(self) -> None:
        for d in (self.storage_dir, self.cache_dir, self.export_dir):
            d.mkdir(parents=True, exist_ok=True)

    def validate_production(self) -> list[str]:
        """Validate settings for production deployment."""
        errors = []
        warnings_list = []

        if self.ENV == "production":
            if self.DEBUG:
                errors.append("DEBUG must be False in production")
            if self.CORS_ORIGINS == "*" or self.CORS_ORIGINS.strip() == "":
                errors.append("CORS_ORIGINS must be explicitly set (no wildcards) in production")
            if not self.SECRET_KEY or len(self.SECRET_KEY) < 32:
                errors.append("SECRET_KEY must be set to a strong random value (>= 32 chars) in production")
            if not self.JWT_SECRET or len(self.JWT_SECRET) < 32:
                errors.append("JWT_SECRET must be set to a strong random value (>= 32 chars) in production")
            if self.CSRF_ENABLED and (not self.CSRF_SECRET or len(self.CSRF_SECRET) < 32):
                errors.append("CSRF_SECRET must be set to a strong random value (>= 32 chars) in production when CSRF is enabled")
            if self.SECRET_KEY and self.JWT_SECRET and self.SECRET_KEY == self.JWT_SECRET:
                warnings_list.append("SECRET_KEY and JWT_SECRET should be different values")
            if self.COOKIE_SAMESITE not in ("lax", "strict", "none"):
                errors.append("COOKIE_SAMESITE must be one of: lax, strict, none")
            if self.WORKER_INLINE:
                warnings_list.append("WORKER_INLINE should be False in production (use separate worker)")
            if "sqlite" in self.DATABASE_URL.lower():
                warnings_list.append("SQLite not recommended for production; use PostgreSQL")
            if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
                errors.append("ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer")

        # Always warn about weak defaults in development
        if self.ENV == "development":
            if self.SECRET_KEY in ("", "supersecretkey", "CHANGE_ME_GENERATE_STRONG_RANDOM_KEY_48_CHARS"):
                warnings_list.append("Using default SECRET_KEY - generate a strong one for production")
            if self.JWT_SECRET in ("", "superjwtsecret", "CHANGE_ME_GENERATE_STRONG_RANDOM_KEY_48_CHARS"):
                warnings_list.append("Using default JWT_SECRET - generate a strong one for production")
            if self.CORS_ORIGINS == "*":
                warnings_list.append("CORS_ORIGINS is wildcard - restrict in production")

        if warnings_list:
            for w in warnings_list:
                warnings.warn(w, UserWarning, stacklevel=2)

        return errors

    def validate_startup(self) -> None:
        """Validate settings at startup, raise on critical errors."""
        if self.ENV != "production":
            # In development, generate strong random secrets when none are set.
            # Set them explicitly to keep sessions across restarts.
            if not self.SECRET_KEY:
                self.SECRET_KEY = _generate_secret(48)
                logger.warning("Generated SECRET_KEY for development; set SECRET_KEY explicitly to keep sessions across restarts")
            if not self.JWT_SECRET:
                self.JWT_SECRET = _generate_secret(48)
                logger.warning("Generated JWT_SECRET for development; set JWT_SECRET explicitly to keep sessions across restarts")
        errors = self.validate_production()
        if errors:
            raise RuntimeError("Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors))


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    settings.validate_startup()
    return settings


settings = get_settings()
