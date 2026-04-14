"""Playwright script validation: Python AST (legacy) and TypeScript structural checks."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

from testagent.config import settings


def validate_playwright_typescript(relative_path: str) -> dict:
    root = settings.output_dir.resolve()
    path = (root / relative_path).resolve()
    if not path.exists() or not str(path).startswith(str(root)):
        return {"ok": False, "error": "File not found or invalid path"}
    if path.suffix.lower() not in (".ts", ".tsx"):
        return {"ok": False, "error": "Expected .ts or .tsx"}
    src = path.read_text(encoding="utf-8")
    if "@playwright/test" not in src:
        return {"ok": False, "error": "Missing import from @playwright/test"}
    if "test(" not in src:
        return {"ok": False, "error": "No test( blocks found"}
    return {"ok": True, "message": "TypeScript structural check OK", "path": str(path)}


def validate_playwright_script(relative_path: str) -> dict:
    root = settings.output_dir.resolve()
    path = (root / relative_path).resolve()
    if not path.exists() or not str(path).startswith(str(root)):
        return {"ok": False, "error": "File not found or invalid path"}
    src = path.read_text(encoding="utf-8")
    try:
        ast.parse(src)
    except SyntaxError as e:
        return {"ok": False, "error": f"SyntaxError: {e}"}
    return {"ok": True, "message": "Python AST parse OK", "path": str(path)}


def run_playwright_list_tests(relative_path: str) -> dict:
    """Optional: `pytest --collect-only` style discovery if pytest available."""
    root = settings.output_dir.resolve()
    path = (root / relative_path).resolve()
    if not path.exists():
        return {"ok": False, "error": "File not found"}
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", str(path), "--collect-only", "-q"],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(root),
        )
        return {
            "ok": r.returncode == 0,
            "stdout": r.stdout[-4000:] if r.stdout else "",
            "stderr": r.stderr[-2000:] if r.stderr else "",
        }
    except FileNotFoundError:
        return {"ok": False, "error": "pytest not available"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "pytest timed out"}
