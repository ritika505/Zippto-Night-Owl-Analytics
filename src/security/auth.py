"""Optional Argon2id password hashing, JWT authentication, and RBAC guards.

Local portfolio demo mode (default):
    `AUTH_ENABLED=false` — analytics endpoints remain frictionless without login
    screens while keeping all auth/RBAC code paths tested and production-ready.

Production mode:
    Set `AUTH_ENABLED=true` and `JWT_SECRET_KEY=<32+ byte secret>` in env.
    Enforces strict JWT signature verification, short `exp`, `iat`/`nbf`, `iss`,
    `aud`, and role-based access control (`Admin`, `Analyst`).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.security.config import ALLOWED_JWT_ALGORITHMS, SecuritySettings, get_security_settings

# OWASP-aligned Argon2id parameters (memory=64 MiB, iterations=3, parallelism=4)
_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

_BEARER_SCHEME = HTTPBearer(auto_error=False)


class Role(str, Enum):
    """Supported RBAC roles."""

    ADMIN = "Admin"
    ANALYST = "Analyst"

    @classmethod
    def parse(cls, value: str) -> Role:
        normalized = (value or "").strip().lower()
        for role in cls:
            if role.value.lower() == normalized:
                return role
        raise ValueError(f"Unsupported role: {value!r}. Expected one of {[r.value for r in cls]}.")


class AuthError(ValueError):
    """Raised when JWT creation or verification fails."""


@dataclass(frozen=True)
class Principal:
    """Authenticated user or explicit local demo context."""

    subject: str
    role: Role
    auth_mode: str  # "jwt" | "disabled_local_demo"
    token_id: str | None = None
    issued_at: datetime | None = None
    expires_at: datetime | None = None


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Password must be a string of at least 8 characters.")
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash in constant time."""
    if not password or not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Return True if an existing Argon2id hash should be upgraded to current params."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


class JWTService:
    """Strict JWT issuer and verifier backed by PyJWT."""

    def __init__(
        self,
        *,
        secret_key: str,
        algorithm: str = "HS256",
        expire_minutes: int = 30,
        issuer: str = "zippto-night-owl",
        audience: str = "zippto-night-owl-api",
        clock_skew_seconds: int = 30,
    ) -> None:
        if not secret_key or len(secret_key.encode("utf-8")) < 32:
            raise AuthError("JWT secret key must be at least 32 bytes.")
        if algorithm not in ALLOWED_JWT_ALGORITHMS:
            raise AuthError(
                f"Algorithm {algorithm!r} is not allowed. Permitted: {sorted(ALLOWED_JWT_ALGORITHMS)}"
            )
        if not (1 <= expire_minutes <= 120):
            raise AuthError("JWT expiration must be between 1 and 120 minutes.")

        self._secret_key = secret_key
        self._algorithm = algorithm
        self._expire_minutes = expire_minutes
        self._issuer = issuer
        self._audience = audience
        self._clock_skew_seconds = clock_skew_seconds

    @classmethod
    def from_settings(cls, settings: SecuritySettings) -> JWTService:
        if not settings.jwt_secret_key:
            raise AuthError("JWT_SECRET_KEY environment variable is not configured.")
        return cls(
            secret_key=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
            expire_minutes=settings.jwt_access_token_expire_minutes,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            clock_skew_seconds=settings.jwt_clock_skew_seconds,
        )

    def create_access_token(
        self,
        *,
        subject: str,
        role: Role | str,
        expires_delta: timedelta | None = None,
        extra_claims: dict[str, Any] | None = None,
    ) -> str:
        """Issue a signed JWT with short `exp`, `iat`, `nbf`, `iss`, `aud`, and `jti`."""
        if not subject or not subject.strip():
            raise AuthError("Token subject ('sub') must not be empty.")
        parsed_role = role if isinstance(role, Role) else Role.parse(role)
        now = datetime.now(tz=timezone.utc)
        delta = expires_delta if expires_delta is not None else timedelta(minutes=self._expire_minutes)
        exp = now + delta

        payload: dict[str, Any] = {
            "sub": subject.strip(),
            "role": parsed_role.value,
            "iss": self._issuer,
            "aud": self._audience,
            "iat": int(now.timestamp()),
            "nbf": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            "jti": secrets.token_urlsafe(16),
        }
        if extra_claims:
            reserved = {"sub", "role", "iss", "aud", "iat", "nbf", "exp", "jti"}
            for key, value in extra_claims.items():
                if key in reserved:
                    raise AuthError(f"Cannot override reserved JWT claim: {key!r}")
                payload[key] = value

        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def verify_token(self, token: str) -> Principal:
        """Strictly verify JWT signature, `exp`, `iat`, `nbf`, `iss`, `aud`, and `role`."""
        if not token or not token.strip():
            raise AuthError("Bearer token is missing.")

        try:
            claims = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                issuer=self._issuer,
                audience=self._audience,
                leeway=self._clock_skew_seconds,
                options={
                    "require": ["sub", "role", "iss", "aud", "iat", "exp", "jti"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthError("Token has expired.") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthError("Invalid authentication token.") from exc

        iat_val = int(claims["iat"])
        exp_val = int(claims["exp"])
        now_ts = int(datetime.now(tz=timezone.utc).timestamp())

        # Explicitly validate iat is not in the future beyond clock skew and exp > iat
        if iat_val > now_ts + self._clock_skew_seconds:
            raise AuthError("Token 'iat' claim is in the future.")
        if exp_val <= iat_val:
            raise AuthError("Token 'exp' must be strictly after 'iat'.")

        try:
            role = Role.parse(str(claims["role"]))
        except ValueError as exc:
            raise AuthError("Token contains an unrecognized role.") from exc

        return Principal(
            subject=str(claims["sub"]),
            role=role,
            auth_mode="jwt",
            token_id=str(claims["jti"]),
            issued_at=datetime.fromtimestamp(iat_val, tz=timezone.utc),
            expires_at=datetime.fromtimestamp(exp_val, tz=timezone.utc),
        )


def _get_settings_for_request(request: Request) -> SecuritySettings:
    settings = getattr(request.app.state, "security_settings", None)
    if settings is None:
        return get_security_settings()
    return settings


def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER_SCHEME),
) -> Principal:
    """FastAPI dependency returning authenticated user or local demo principal.

    When `AUTH_ENABLED=false` (default local portfolio demo), returns an
    explicit `disabled_local_demo` principal so no login friction is added.
    When `AUTH_ENABLED=true`, strictly requires and verifies Bearer JWT.
    """
    settings = _get_settings_for_request(request)
    if not settings.auth_enabled:
        return Principal(
            subject="local-demo-user",
            role=Role.ADMIN,
            auth_mode="disabled_local_demo",
        )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    jwt_service = getattr(request.app.state, "jwt_service", None) or JWTService.from_settings(settings)
    try:
        return jwt_service.verify_token(credentials.credentials)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def require_roles(*allowed_roles: Role) -> Callable[..., Principal]:
    """FastAPI dependency enforcing RBAC roles when authentication is enabled."""
    allowed = frozenset(allowed_roles)

    def _dependency(
        request: Request,
        principal: Principal = Depends(get_current_principal),
    ) -> Principal:
        settings = _get_settings_for_request(request)
        if not settings.auth_enabled:
            return principal
        if principal.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource.",
            )
        return principal

    return _dependency
