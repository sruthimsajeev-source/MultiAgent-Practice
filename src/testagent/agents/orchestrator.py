"""Orchestrator — wires 3 agents, memory, and tool calls."""

from __future__ import annotations

import json
import re

from testagent.agents.automation_engineer import run_automation_engineer
from testagent.agents.coverage_auditor import run_coverage_auditor
from testagent.agents.qa_analyst import run_qa_analyst
from testagent.config import settings
from testagent.memory.session_store import SessionMemory, SessionRecord
from testagent.tools.coverage_tool import format_coverage_markdown
from testagent.tools.registry import ToolRegistry, get_default_registry


def _slug(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s.lower())
    s = re.sub(r"[-\s]+", "_", s).strip("_")
    return (s[:40] or "feature").strip("_")


async def run_pipeline(
    feature_text: str,
    *,
    source_type: str = "text",
    jira_issue_key: str | None = None,
    upload_filename: str | None = None,
    memory: SessionMemory | None = None,
    tools: ToolRegistry | None = None,
    session_id: str | None = None,
) -> SessionRecord:
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    mem = memory or SessionMemory()
    reg = tools or get_default_registry()

    if session_id:
        rec = mem.load(session_id)
        if rec is None:
            rec = mem.new_session(feature_text)
    else:
        rec = mem.new_session(feature_text)

    rec.feature_text = feature_text
    rec.source_type = source_type
    rec.jira_issue_key = jira_issue_key
    rec.upload_filename = upload_filename
    rec.append_trace("Orchestrator", "start", f"source={source_type}")

    # --- Agent 1: QA Analyst ---
    mode_gherkin, gherkin = await run_qa_analyst(feature_text)
    rec.gherkin = gherkin
    rec.append_trace("QA_Analyst", "generated_gherkin", f"mode={mode_gherkin}")

    gh_name = f"features/{_slug(feature_text[:80])}.feature"
    w1 = reg.execute("write_text_file", relative_path=gh_name, content=gherkin)
    rec.log_tool("write_text_file", {"relative_path": gh_name}, w1)
    if w1.get("ok"):
        rec.gherkin_path = w1["path"]

    # --- Agent 2: Automation Engineer ---
    mode_pw, playwright = await run_automation_engineer(feature_text, gherkin)
    rec.playwright_script = playwright
    rec.append_trace("Automation_Engineer", "generated_playwright", f"mode={mode_pw}")

    pw_name = f"playwright/{_slug(feature_text[:80])}.spec.ts"
    w2 = reg.execute("write_text_file", relative_path=pw_name, content=playwright)
    rec.log_tool("write_text_file", {"relative_path": pw_name}, w2)
    if w2.get("ok"):
        rec.playwright_path = w2["path"]

    v = reg.execute("validate_playwright_typescript", relative_path=pw_name)
    rec.log_tool("validate_playwright_typescript", {"relative_path": pw_name}, v)
    rec.append_trace("Orchestrator", "validate_playwright_ts", str(v.get("ok")))

    # --- Agent 3: Coverage Auditor ---
    cov = await run_coverage_auditor(feature_text, gherkin, reg)
    rec.coverage_report = cov
    rec.log_tool(
        "analyze_coverage_gaps",
        {"feature_text": "[truncated]", "gherkin": "[truncated]"},
        {k: cov[k] for k in cov if k != "narrative"},
    )
    rec.append_trace("Coverage_Auditor", "report", f"ratio={cov.get('coverage_ratio')}")

    slug = _slug(feature_text[:80])
    cov_json_rel = f"coverage/{slug}_coverage.json"
    cov_md_rel = f"coverage/{slug}_coverage.md"
    wj = reg.execute(
        "write_text_file",
        relative_path=cov_json_rel,
        content=json.dumps(cov, indent=2, ensure_ascii=False),
    )
    rec.log_tool("write_text_file", {"relative_path": cov_json_rel}, wj)
    if wj.get("ok"):
        rec.coverage_json_path = wj["path"]

    wm = reg.execute(
        "write_text_file",
        relative_path=cov_md_rel,
        content=format_coverage_markdown(cov),
    )
    rec.log_tool("write_text_file", {"relative_path": cov_md_rel}, wm)
    if wm.get("ok"):
        rec.coverage_markdown_path = wm["path"]

    mem.save(rec)
    return rec
