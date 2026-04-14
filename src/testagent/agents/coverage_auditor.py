"""Agent 3 — Coverage Auditor: invokes analyze_coverage_gaps tool + optional LLM narrative."""

from __future__ import annotations

from testagent.llm.client import chat_completion, has_llm
from testagent.prompts import COVERAGE_AUDITOR_SYSTEM_PROMPT
from testagent.tools.registry import ToolRegistry


async def run_coverage_auditor(
    feature_text: str,
    gherkin: str,
    tools: ToolRegistry,
) -> dict:
    raw = tools.execute("analyze_coverage_gaps", feature_text=feature_text, gherkin=gherkin)
    if not has_llm():
        return {**raw, "narrative": raw.get("summary", "")}

    gap_summary = str(raw.get("likely_gaps", []))[:2000]
    user = (
        f"Feature:\n{feature_text[:3000]}\n\nGherkin excerpt:\n{gherkin[:4000]}\n\n"
        f"Structured gap analysis JSON:\n{raw}\n\n"
        "Write 5-8 bullet points for testers: what to add or strengthen. Be specific."
    )
    narrative = await chat_completion(
        [
            {
                "role": "system",
                "content": COVERAGE_AUDITOR_SYSTEM_PROMPT,
            },
            {"role": "user", "content": user},
        ],
        temperature=0.2,
    )
    return {**raw, "narrative": narrative.strip()}
