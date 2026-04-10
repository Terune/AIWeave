from __future__ import annotations

import io
import pathlib
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from scripts import check_command_surface


class CommandSurfaceTests(unittest.TestCase):
    @mock.patch("app.db.migrations.run_migrations")
    @mock.patch("scripts.check_command_surface.load_settings_from_env")
    def test_db_migrate_target_runs_migrations(
        self,
        mock_load_settings: mock.Mock,
        mock_run_migrations: mock.Mock,
    ) -> None:
        mock_load_settings.return_value = mock.Mock(database_url="postgresql://db-url")

        with mock.patch.object(sys, "argv", ["check_command_surface.py", "db-migrate"]):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = check_command_surface.main()

        self.assertEqual(exit_code, 0)
        mock_run_migrations.assert_called_once_with("postgresql://db-url")
        self.assertIn("api db-migrate succeeded", stdout.getvalue())

    def test_unknown_target_returns_non_zero(self) -> None:
        with mock.patch.object(sys, "argv", ["check_command_surface.py", "nope"]):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = check_command_surface.main()

        self.assertEqual(exit_code, 1)
        self.assertIn("unknown target", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
