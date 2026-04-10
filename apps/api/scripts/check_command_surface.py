"""Bootstrap placeholder command target for API-side Make aliases."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import load_settings_from_env


ALLOWED = {
    "lint",
    "typecheck",
    "seed",
    "demo-smoke",
    "db-migrate",
}


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python apps/api/scripts/check_command_surface.py <target>")
        return 1

    target = sys.argv[1]
    if target not in ALLOWED:
        print(f"unknown target '{target}'")
        return 1

    if target == "db-migrate":
        try:
            from app.db.migrations import run_migrations

            settings = load_settings_from_env()
            run_migrations(settings.database_url)
        except Exception as exc:  # pragma: no cover - narrow command wrapper
            print(f"api db-migrate failed: {exc}")
            return 1

        print("api db-migrate succeeded.")
        return 0

    print(f"api scaffold command '{target}' is wired.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
