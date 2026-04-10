"""Filesystem-backed storage helpers for source payloads."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.config import Settings, get_settings


def generate_storage_path(
    project_id: str,
    filename: str,
    *,
    source_id: str | None = None,
    version_id: str | None = None,
    settings: Settings | None = None,
) -> str:
    runtime_settings = settings or get_settings()
    safe_filename = Path(filename).name
    resolved_source_id = source_id or hashlib.sha256(f"{project_id}:{safe_filename}".encode("utf-8")).hexdigest()[:36]
    resolved_version_id = version_id or hashlib.sha256(f"{project_id}:{safe_filename}:v1".encode("utf-8")).hexdigest()[:36]
    return str(
        Path(runtime_settings.storage_root)
        / "projects"
        / project_id
        / "sources"
        / resolved_source_id
        / resolved_version_id
        / safe_filename
    )


def save_file(file_bytes: bytes, path: str) -> str:
    target_path = Path(path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    _ = target_path.write_bytes(file_bytes)
    return str(target_path)


def read_file(path: str, settings: Settings | None = None) -> bytes:
    runtime_settings = settings or get_settings()
    target_path = Path(path)

    if not target_path.is_absolute():
        target_path = Path(runtime_settings.storage_root) / target_path

    return target_path.read_bytes()
