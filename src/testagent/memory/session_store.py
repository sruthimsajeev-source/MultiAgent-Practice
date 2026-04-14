"""Persistent session memory for multi-step agent runs."""

from __future__ import annotations

import json
import uuid
from dataclasses import MISSING, asdict, dataclass, field, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from testagent.config import settings


@dataclass
class SessionRecord:
    session_id: str
    created_at: str
    feature_text: str
    source_type: str = "text"  # text | jira | upload
    jira_issue_key: str | None = None
    upload_filename: str | None = None
    gherkin: str = ""
    playwright_script: str = ""
    playwright_path: str = ""
    gherkin_path: str = ""
    coverage_json_path: str = ""
    coverage_markdown_path: str = ""
    coverage_report: dict[str, Any] = field(default_factory=dict)
    agent_trace: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def append_trace(self, agent: str, step: str, detail: str | None = None) -> None:
        self.agent_trace.append(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "agent": agent,
                "step": step,
                "detail": detail,
            }
        )

    def log_tool(self, name: str, args: dict[str, Any], result: dict[str, Any]) -> None:
        self.tool_calls.append(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "tool": name,
                "args": args,
                "result": result,
            }
        )


def _session_record_from_dict(raw: dict[str, Any]) -> "SessionRecord":
    kwargs: dict[str, Any] = {}
    for f in fields(SessionRecord):
        if f.name in raw:
            kwargs[f.name] = raw[f.name]
        elif f.default_factory is not MISSING:
            kwargs[f.name] = f.default_factory()
        elif f.default is not MISSING:
            kwargs[f.name] = f.default
        else:
            raise ValueError(f"Missing required field in session JSON: {f.name}")
    return SessionRecord(**kwargs)


class SessionMemory:
    """File-backed JSON store (simple, inspectable, competition-demo friendly)."""

    def __init__(self, base: Path | None = None) -> None:
        self.base = base or settings.data_dir
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id: str) -> Path:
        return self.base / f"{session_id}.json"

    def new_session(self, feature_text: str) -> SessionRecord:
        sid = str(uuid.uuid4())
        rec = SessionRecord(
            session_id=sid,
            created_at=datetime.now(timezone.utc).isoformat(),
            feature_text=feature_text,
        )
        self.save(rec)
        return rec

    def save(self, rec: SessionRecord) -> None:
        p = self._path(rec.session_id)
        p.write_text(json.dumps(asdict(rec), indent=2, ensure_ascii=False), encoding="utf-8")

    def load(self, session_id: str) -> SessionRecord | None:
        p = self._path(session_id)
        if not p.exists():
            return None
        raw = json.loads(p.read_text(encoding="utf-8"))
        allowed = {f.name for f in fields(SessionRecord)}
        filtered = {k: v for k, v in raw.items() if k in allowed}
        return _session_record_from_dict(filtered)

    def list_sessions(self) -> list[str]:
        return sorted(p.stem for p in self.base.glob("*.json"))
