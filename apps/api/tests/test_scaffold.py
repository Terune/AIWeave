from __future__ import annotations

import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.core.config import REQUIRED_ENV_VARS, load_settings_from_env


class ConfigContractTests(unittest.TestCase):
    def test_missing_env_raises_clear_error(self) -> None:
        backup = dict(os.environ)
        try:
            for key in REQUIRED_ENV_VARS:
                os.environ.pop(key, None)

            with self.assertRaises(ValueError) as ctx:
                load_settings_from_env()

            message = str(ctx.exception)
            self.assertIn("Missing required API environment variables", message)
            self.assertIn("DATABASE_URL", message)
        finally:
            os.environ.clear()
            os.environ.update(backup)

    def test_invalid_api_port_raises_clear_error(self) -> None:
        backup = dict(os.environ)
        try:
            for key in REQUIRED_ENV_VARS:
                os.environ[key] = "test"

            os.environ["API_PORT"] = "not-an-int"

            with self.assertRaises(ValueError) as ctx:
                load_settings_from_env()

            self.assertEqual(str(ctx.exception), "API_PORT must be an integer")
        finally:
            os.environ.clear()
            os.environ.update(backup)


if __name__ == "__main__":
    unittest.main()
