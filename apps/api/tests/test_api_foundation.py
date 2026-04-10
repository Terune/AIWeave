from __future__ import annotations

import os
import pathlib
import sys
import unittest
from unittest import mock

from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.core.config import reset_settings_cache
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


class ApiFoundationTests(unittest.TestCase):
    _backup: dict[str, str] = {}

    def setUp(self) -> None:
        self._backup = dict(os.environ)
        os.environ.update(TEST_ENV)
        reset_settings_cache()

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._backup)
        reset_settings_cache()

    def test_health_live_returns_200(self) -> None:
        client = TestClient(create_app())

        response = client.get("/health/live")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @mock.patch("app.main.check_database_connection", return_value=True)
    def test_health_ready_returns_200_when_database_available(self, _mock_db: mock.Mock) -> None:
        client = TestClient(create_app())

        response = client.get("/health/ready")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ready"})

    @mock.patch("app.main.check_database_connection", return_value=False)
    def test_health_ready_returns_503_when_database_unavailable(self, _mock_db: mock.Mock) -> None:
        client = TestClient(create_app())

        response = client.get("/health/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "database unavailable"})


if __name__ == "__main__":
    unittest.main()
