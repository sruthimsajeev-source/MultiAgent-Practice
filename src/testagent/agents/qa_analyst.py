"""Agent 1 — QA Analyst: feature description → Gherkin."""

from __future__ import annotations

from testagent.heuristics import fallback_gherkin
from testagent.llm.client import chat_completion, has_llm
from testagent.prompts import QA_ANALYST_SYSTEM_PROMPT


async def run_qa_analyst(feature_text: str) -> tuple[str, str]:
    """
    Returns (mode, gherkin_text) where mode is 'llm' or 'heuristic'.
    """
    if not has_llm():
        return "heuristic", fallback_gherkin(feature_text)

    user = f"Feature description:\n\n{feature_text}\n\nProduce Gherkin for this feature."
    text = await chat_completion(
        [
            {"role": "system", "content": QA_ANALYST_SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
        temperature=0.25,
    )
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:])
    return "llm", text.strip()
