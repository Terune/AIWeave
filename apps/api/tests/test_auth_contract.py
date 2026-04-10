from __future__ import annotations

import os
import pathlib
import sys
import time
import unittest

import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.core.auth import BackendTokenError, verify_backend_token
from app.core.config import reset_settings_cache
from app.api.v1.auth import get_me
from app.main import create_app


TEST_ENV = {
    "API_ENV": "test",
    "API_HOST": "127.0.0.1",
    "API_PORT": "8000",
    "DATABASE_URL": "postgresql://aiweave:aiweave@localhost:5432/aiweave",
    "EMBEDDING_PROVIDER": "fake",
    "LLM_PROVIDER": "fake",
    "LLM_MODEL": "test-model",
    "INTERNAL_BACKEND_TOKEN_AUDIENCE": "aiweave-api",
    "INTERNAL_BACKEND_TOKEN_SECRET": "test-secret",
    "STORAGE_ROOT": "./tmp-storage",
}


def make_token(*, aud: str = "aiweave-api", exp_offset_seconds: int = 120) -> str:
    now = int(time.time())
    payload = {
        "user_id": "user-123",
        "email": "user@example.com",
        "aud": aud,
        "exp": now + exp_offset_seconds,
    }
    return jwt.encode(payload, TEST_ENV["INTERNAL_BACKEND_TOKEN_SECRET"], algorithm="HS256")


class AuthContractTests(unittest.TestCase):
    _backup: dict[str, str] = {}

    def setUp(self) -> None:
        self._backup = dict(os.environ)
        os.environ.update(TEST_ENV)
        reset_settings_cache()

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._backup)
        reset_settings_cache()

    def test_verify_backend_token_accepts_valid_token(self) -> None:
        claims = verify_backend_token(make_token())

        self.assertEqual(claims.user_id, "user-123")
        self.assertEqual(claims.email, "user@example.com")
        self.assertEqual(claims.aud, "aiweave-api")

    def test_verify_backend_token_rejects_wrong_audience(self) -> None:
        with self.assertRaises(BackendTokenError):
            verify_backend_token(make_token(aud="wrong-audience"))

    def test_verify_backend_token_rejects_expired_token(self) -> None:
        with self.assertRaises(BackendTokenError):
            verify_backend_token(make_token(exp_offset_seconds=-120))

    def test_auth_me_returns_identity_for_valid_token(self) -> None:
        body = get_me(
            HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials=make_token(),
            )
        )

        self.assertEqual(body["user_id"], "user-123")
        self.assertEqual(body["email"], "user@example.com")

    def test_auth_me_rejects_missing_token(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            get_me(None)

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Missing backend bearer token", str(ctx.exception.detail))

    def test_auth_me_route_rejects_invalid_token(self) -> None:
        client = TestClient(create_app())
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("Invalid backend token", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
