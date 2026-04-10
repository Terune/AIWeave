"""Chunking helpers for parsed source text."""

from __future__ import annotations


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[dict[str, str | int]]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")
    if overlap < 0:
        raise ValueError("overlap must be greater than or equal to 0")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    if not text:
        return []

    chunks: list[dict[str, str | int]] = []
    cursor = 0
    chunk_index = 0
    step = chunk_size - overlap

    while cursor < len(text):
        content = text[cursor : cursor + chunk_size]
        chunks.append(
            {
                "chunk_id": f"chunk-{chunk_index:04d}",
                "chunk_index": chunk_index,
                "content": content,
                "excerpt": content[:200],
            }
        )
        chunk_index += 1
        cursor += step

    return chunks
