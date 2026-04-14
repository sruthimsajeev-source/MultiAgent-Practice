"""File read/write tools for agent artifacts."""

from __future__ import annotations

from pathlib import Path

from testagent.config import settings


def write_text_file(relative_path: str, content: str) -> dict:
    root = settings.output_dir.resolve()
    path = (root / relative_path).resolve()
    if not str(path).startswith(str(root)):
        return {"ok": False, "error": "Path escapes output directory"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path)}


def read_text_file(relative_path: str) -> dict:
    root = settings.output_dir.resolve()
    path = (root / relative_path).resolve()
    if not path.exists() or not str(path).startswith(str(root)):
        return {"ok": False, "error": "File not found or invalid path"}
    return {"ok": True, "content": path.read_text(encoding="utf-8")}
