"""FastAPI web UI for the agentic test automation pipeline."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from testagent.agents.orchestrator import run_pipeline
from testagent.config import settings
from testagent.feature_quality import assess_feature_quality
from testagent.ingest.documents import parse_requirement_document
from testagent.ingest.jira_client import fetch_jira_issue_as_feature_text, jira_configured
from testagent.memory.session_store import SessionMemory
from testagent.prompts import (
    AUTOMATION_ENGINEER_SYSTEM_PROMPT,
    COVERAGE_AUDITOR_SYSTEM_PROMPT,
    QA_ANALYST_SYSTEM_PROMPT,
)
from testagent.tools.registry import get_default_registry

STATIC_DIR = _ROOT / "static"
app = FastAPI(title="AI Test Automation Assistant", version="1.0.0")


class RunBody(BaseModel):
    feature_text: str = Field(..., min_length=3, description="Feature / user story description")


class JiraRunBody(BaseModel):
    issue_key: str = Field(..., min_length=2, description="Jira issue key, e.g. PROJ-123")


class FeatureQualityBody(BaseModel):
    feature_text: str = Field(..., min_length=3)


def _session_json(rec) -> dict:
    return {
        "session_id": rec.session_id,
        "source_type": rec.source_type,
        "jira_issue_key": rec.jira_issue_key,
        "upload_filename": rec.upload_filename,
        "feature_text": rec.feature_text,
        "gherkin": rec.gherkin,
        "playwright_script": rec.playwright_script,
        "gherkin_path": rec.gherkin_path,
        "playwright_path": rec.playwright_path,
        "coverage_json_path": rec.coverage_json_path,
        "coverage_markdown_path": rec.coverage_markdown_path,
        "coverage_report": rec.coverage_report,
        "feature_quality": assess_feature_quality(rec.feature_text),
        "agent_trace": rec.agent_trace,
        "tool_calls": rec.tool_calls,
    }


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(500, "static/index.html missing")
    return index_path.read_text(encoding="utf-8")


@app.get("/api/health")
async def health() -> dict:
    return {
        "ok": True,
        "llm_configured": bool(
            settings.openrouter_api_key or settings.openai_api_key or settings.ollama_base_url
        ),
        "jira_configured": jira_configured(),
        "provider": "openrouter"
        if settings.openrouter_api_key
        else ("ollama" if settings.ollama_base_url else ("openai" if settings.openai_api_key else None)),
    }


@app.get("/api/tools")
async def list_tools() -> dict:
    return {"tools": get_default_registry().list_tools()}


@app.get("/api/prompts")
async def prompts() -> dict:
    return {
        "qa_analyst": QA_ANALYST_SYSTEM_PROMPT,
        "automation_engineer": AUTOMATION_ENGINEER_SYSTEM_PROMPT,
        "coverage_auditor": COVERAGE_AUDITOR_SYSTEM_PROMPT,
    }


@app.post("/api/feature-quality")
async def feature_quality(body: FeatureQualityBody) -> dict:
    return assess_feature_quality(body.feature_text)


@app.post("/api/run")
async def api_run(body: RunBody) -> JSONResponse:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    try:
        rec = await run_pipeline(body.feature_text, source_type="text")
    except Exception as e:
        raise HTTPException(500, str(e)) from e
    return JSONResponse(_session_json(rec))


@app.post("/api/run/jira")
async def api_run_jira(body: JiraRunBody) -> JSONResponse:
    if not jira_configured():
        raise HTTPException(
            400,
            "Jira not configured. Set JIRA_HOST, JIRA_EMAIL, JIRA_API_TOKEN in .env",
        )
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    key = body.issue_key.strip().upper()
    try:
        text = await fetch_jira_issue_as_feature_text(key)
        rec = await run_pipeline(text, source_type="jira", jira_issue_key=key)
    except Exception as e:
        raise HTTPException(500, str(e)) from e
    return JSONResponse(_session_json(rec))


@app.post("/api/run/upload")
async def api_run_upload(file: UploadFile = File(...)) -> JSONResponse:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    name = file.filename or "requirements.txt"
    try:
        raw = await file.read()
        text = parse_requirement_document(name, raw)
        if len(text.strip()) < 3:
            raise ValueError("Extracted text is empty or too short")
        rec = await run_pipeline(text, source_type="upload", upload_filename=name)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, str(e)) from e
    return JSONResponse(_session_json(rec))


@app.get("/api/session/{session_id}")
async def get_session(session_id: str) -> JSONResponse:
    mem = SessionMemory()
    rec = mem.load(session_id)
    if rec is None:
        raise HTTPException(404, "session not found")
    return JSONResponse(_session_json(rec))


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
