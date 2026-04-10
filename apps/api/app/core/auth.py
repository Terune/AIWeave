"""Backend-token verification primitives for internal auth contract."""

from __future__ import annotations

from dataclasses import dataclass

import jwt
from jwt import InvalidTokenError

from app.core.config import Settings, get_settings


class BackendTokenError(ValueError):
    """Raised when an internal backend token violates contract."""


@dataclass(frozen=True)
class BackendTokenClaims:
    user_id: str
    email: str
    aud: str
    exp: int


def verify_backend_token(token: str, settings: Settings | None = None) -> BackendTokenClaims:
    runtime_settings = settings or get_settings()

    try:
        payload = jwt.decode(
            token,
            runtime_settings.internal_backend_token_secret,
            algorithms=[runtime_settings.internal_backend_token_algorithm],
            audience=runtime_settings.internal_backend_token_audience,
            options={"require": ["aud", "exp"]},
            leeway=runtime_settings.internal_backend_token_leeway_seconds,
        )
    except InvalidTokenError as exc:
        raise BackendTokenError(f"Invalid backend token: {exc}") from exc

    user_id = payload.get("user_id")
    email = payload.get("email")
    aud = payload.get("aud")
    exp = payload.get("exp")

    if not isinstance(user_id, str) or not user_id:
        raise BackendTokenError("Invalid backend token: missing non-empty user_id claim")
    if not isinstance(email, str) or not email:
        raise BackendTokenError("Invalid backend token: missing non-empty email claim")
    if not isinstance(aud, str) or not aud:
        raise BackendTokenError("Invalid backend token: missing non-empty aud claim")
    if not isinstance(exp, int):
        raise BackendTokenError("Invalid backend token: exp claim must be an integer")

    return BackendTokenClaims(user_id=user_id, email=email, aud=aud, exp=exp)
