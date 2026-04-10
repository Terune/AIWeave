"""Alembic command helpers used by command surface scripts."""

from __future__ import annotations

from pathlib import Path


def build_alembic_config(database_url: str):
    from alembic.config import Config

    api_root = Path(__file__).resolve().parents[2]
    config = Config(str(api_root / "alembic.ini"))
    config.set_main_option("script_location", str(api_root / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def run_migrations(database_url: str) -> None:
    from alembic import command

    command.upgrade(build_alembic_config(database_url), "head")
