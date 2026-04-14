"""Agent 2 — Automation Engineer: Gherkin → Playwright TypeScript (@playwright/test)."""

from __future__ import annotations

from testagent.heuristics import fallback_playwright_typescript
from testagent.llm.client import chat_completion, has_llm
from testagent.prompts import AUTOMATION_ENGINEER_SYSTEM_PROMPT


async def run_automation_engineer(feature_text: str, gherkin: str) -> tuple[str, str]:
    if not has_llm():
        return "heuristic", fallback_playwright_typescript(gherkin, feature_text)

    user = f"Feature context:\n{feature_text[:4000]}\n\nGherkin:\n{gherkin[:12000]}\n\nEmit the full .spec.ts module."
    text = await chat_completion(
        [{"role": "system", "content": AUTOMATION_ENGINEER_SYSTEM_PROMPT}, {"role": "user", "content": user}],
        temperature=0.15,
    )
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].replace("```", "").strip() in ("typescript", "ts", ""):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines)
    return "llm", text.strip()
