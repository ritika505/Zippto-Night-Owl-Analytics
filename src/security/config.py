"""Environment-driven security configuration with production guardrails.

Never hardcodes cryptographic keys, JWT secrets, or user credentials.
Reads exclusively from process environment variables (optionally loaded from
a local untracked `.env` file via python-dotenv with override=False).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, model_validator

ROOT_DIR = Path(__file__).resolve().parent.parent.parent

DEFAULT_LOCAL_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)

ALLOWED_JWT_ALGORITHMS: frozenset[str] = frozenset({"HS256", "HS384", "HS512"})


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Invalid boolean environment value: {value!r}")


def _parse_csv_list(value: str | None, default: tuple[str, ...]) -> list[str]:
    if value is None or value.strip() == "":
        return list(default)
    return [item.strip() for item in value.split(",") if item.strip()]


class SecuritySettings(BaseModel):
    """Validated security configuration loaded strictly from environment."""

    app_env: Literal["development", "staging", "production", "test"] = "development"
    auth_enabled: bool = False
    enable_hsts: bool = False
    expose_api_docs: bool = True
    duckdb_read_only: bool = True

    # Encryption at rest (AES-256-GCM) — loaded lazily when crypto module is invoked
    encryption_active_key_id: str = Field(default="v1", min_length=1, max_length=32)
    encryption_master_key: str | None = None
    encryption_legacy_keys: str | None = None
    pii_hash_salt: str | None = None

    # JWT authentication (required when auth_enabled=True)
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=30, ge=5, le=120)
    jwt_issuer: str = "zippto-night-owl"
    jwt_audience: str = "zippto-night-owl-api"
    jwt_clock_skew_seconds: int = Field(default=30, ge=0, le=120)

    # CORS & Trusted Hosts
    cors_allowed_origins: list[str] = Field(default_factory=lambda: list(DEFAULT_LOCAL_CORS_ORIGINS))
    cors_allow_credentials: bool = True
    trusted_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "testserver"]
    )

    # Rate limits (slowapi notation)
    rate_limit_enabled: bool = True
    rate_limit_default: str = "120/minute"
    rate_limit_ask: str = "30/minute"
    rate_limit_export: str = "20/minute"
    rate_limit_auth: str = "10/minute"

    @field_validator("jwt_algorithm")
    @classmethod
    def _validate_jwt_alg(cls, value: str) -> str:
        if value not in ALLOWED_JWT_ALGORITHMS:
            raise ValueError(
                f"Unsupported JWT_ALGORITHM={value!r}. Allowed: {sorted(ALLOWED_JWT_ALGORITHMS)}"
            )
        return value

    @field_validator("encryption_active_key_id")
    @classmethod
    def _validate_key_id(cls, value: str) -> str:
        if ":" in value or " " in value:
            raise ValueError("ENCRYPTION_ACTIVE_KEY_ID must not contain ':' or whitespace.")
        return value

    @model_validator(mode="after")
    def _validate_cross_field_rules(self) -> SecuritySettings:
        if self.cors_allow_credentials and "*" in self.cors_allowed_origins:
            raise ValueError(
                "Wildcard '*' in CORS_ALLOWED_ORIGINS is forbidden when credentials are enabled."
            )
        if self.app_env == "production":
            # In production, enforce HSTS and disable public OpenAPI unless explicitly overridden
            if not self.enable_hsts:
                object.__setattr__(self, "enable_hsts", True)
        if self.auth_enabled:
            if not self.jwt_secret_key or len(self.jwt_secret_key.encode("utf-8")) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to at least 32 bytes when AUTH_ENABLED=true."
                )
        return self

    @classmethod
    def from_env(cls, *, load_dotenv_file: bool = True) -> SecuritySettings:
        """Build validated SecuritySettings from process environment variables."""
        if load_dotenv_file:
            env_path = ROOT_DIR / ".env"
            if env_path.exists():
                load_dotenv(env_path, override=False)

        app_env = os.getenv("APP_ENV", "development").strip().lower()
        trusted_hosts = _parse_csv_list(
            os.getenv("TRUSTED_HOSTS"),
            default=("localhost", "127.0.0.1", "testserver"),
        )
        # Render injects the service's exact external hostname; allow it without wildcards
        render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
        if render_host and render_host not in trusted_hosts:
            trusted_hosts.append(render_host)
        return cls(
            app_env=app_env,  # type: ignore[arg-type]
            auth_enabled=_parse_bool(os.getenv("AUTH_ENABLED"), default=False),
            enable_hsts=_parse_bool(
                os.getenv("ENABLE_HSTS"),
                default=(app_env == "production"),
            ),
            expose_api_docs=_parse_bool(
                os.getenv("EXPOSE_API_DOCS"),
                default=(app_env != "production"),
            ),
            duckdb_read_only=_parse_bool(os.getenv("DUCKDB_READ_ONLY"), default=True),
            encryption_active_key_id=os.getenv("ENCRYPTION_ACTIVE_KEY_ID", "v1").strip() or "v1",
            encryption_master_key=os.getenv("ENCRYPTION_MASTER_KEY") or None,
            encryption_legacy_keys=os.getenv("ENCRYPTION_LEGACY_KEYS") or None,
            pii_hash_salt=os.getenv("PII_HASH_SALT") or None,
            jwt_secret_key=os.getenv("JWT_SECRET_KEY") or None,
            jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256").strip().upper(),
            jwt_access_token_expire_minutes=int(
                os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30").strip()
            ),
            jwt_issuer=os.getenv("JWT_ISSUER", "zippto-night-owl").strip(),
            jwt_audience=os.getenv("JWT_AUDIENCE", "zippto-night-owl-api").strip(),
            jwt_clock_skew_seconds=int(os.getenv("JWT_CLOCK_SKEW_SECONDS", "30").strip()),
            cors_allowed_origins=_parse_csv_list(
                os.getenv("CORS_ALLOWED_ORIGINS"),
                default=DEFAULT_LOCAL_CORS_ORIGINS,
            ),
            cors_allow_credentials=_parse_bool(os.getenv("CORS_ALLOW_CREDENTIALS"), default=True),
            trusted_hosts=trusted_hosts,
            rate_limit_enabled=_parse_bool(os.getenv("RATE_LIMIT_ENABLED"), default=True),
            rate_limit_default=os.getenv("RATE_LIMIT_DEFAULT", "120/minute").strip(),
            rate_limit_ask=os.getenv("RATE_LIMIT_ASK", "30/minute").strip(),
            rate_limit_export=os.getenv("RATE_LIMIT_EXPORT", "20/minute").strip(),
            rate_limit_auth=os.getenv("RATE_LIMIT_AUTH", "10/minute").strip(),
        )


@lru_cache(maxsize=1)
def get_security_settings() -> SecuritySettings:
    """Cached accessor for process-wide security settings."""
    return SecuritySettings.from_env()
