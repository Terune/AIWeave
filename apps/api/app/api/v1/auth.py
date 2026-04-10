"""Narrow auth contract endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.auth import BackendTokenClaims, BackendTokenError, verify_backend_token

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> BackendTokenClaims:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing backend bearer token",
        )

    try:
        claims = verify_backend_token(credentials.credentials)
    except BackendTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    return claims


@router.get("/me")
def get_me(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, str | int]:
    claims = get_current_user(credentials)

    return {
        "user_id": claims.user_id,
        "email": claims.email,
        "aud": claims.aud,
        "exp": claims.exp,
    }
