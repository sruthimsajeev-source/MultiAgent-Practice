"""Coverage gap analysis: feature text vs Gherkin scenarios (keyword overlap)."""

from __future__ import annotations

import re


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", text.lower())
    stop = {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "must",
        "should",
        "when",
        "then",
        "given",
        "user",
        "system",
        "can",
        "has",
        "are",
        "not",
        "any",
        "all",
        "use",
        "using",
    }
    return {w for w in words if w not in stop}


def _scenario_blocks(gherkin: str) -> list[str]:
    parts = re.split(r"(?=^\s*Scenario(?:\s+Outline)?:)", gherkin, flags=re.MULTILINE)
    return [p.strip() for p in parts if p.strip()]


def analyze_coverage_gaps(feature_text: str, gherkin: str) -> dict:
    """
    Heuristic coverage: requirement-like sentences vs scenario keyword coverage.
    No embeddings required — works offline for demos and CI.
    """
    feature_tokens = _tokens(feature_text)
    scenarios = _scenario_blocks(gherkin)
    scenario_text = "\n".join(scenarios)
    covered = feature_tokens & _tokens(scenario_text)
    gap_tokens = sorted(feature_tokens - _tokens(scenario_text))

    # Requirement-ish lines (bullets or short sentences)
    lines = [ln.strip() for ln in re.split(r"[\n;]", feature_text) if len(ln.strip()) > 12]
    uncovered_requirements: list[dict] = []
    for line in lines[:40]:
        lt = _tokens(line)
        if not lt:
            continue
        overlap = len(lt & _tokens(scenario_text)) / max(len(lt), 1)
        if overlap < 0.25:
            uncovered_requirements.append(
                {
                    "snippet": line[:200],
                    "overlap_score": round(overlap, 3),
                    "missing_concepts": sorted(lt - _tokens(scenario_text))[:12],
                }
            )

    score = 0.0
    if feature_tokens:
        score = round(len(covered) / len(feature_tokens), 3)

    n_scenarios = len(re.findall(r"^\s*Scenario(?:\s+Outline)?:", gherkin, flags=re.MULTILINE))
    return {
        "feature_token_count": len(feature_tokens),
        "covered_token_count": len(covered),
        "coverage_ratio": score,
        "scenario_count": n_scenarios,
        "likely_gaps": gap_tokens[:30],
        "uncovered_requirement_lines": uncovered_requirements[:15],
        "summary": _summary(score, len(uncovered_requirements)),
    }


def _summary(ratio: float, n_gaps: int) -> str:
    if ratio >= 0.7 and n_gaps <= 2:
        return "Strong alignment between feature description and Gherkin; review minor gaps."
    if ratio >= 0.45:
        return "Moderate coverage; add scenarios for listed requirement lines and missing concepts."
    return "Low keyword overlap; expand Gherkin scenarios to reflect the full feature description."


def format_coverage_markdown(cov: dict) -> str:
    """Human-readable report for generated_tests/coverage/*.md."""
    lines = [
        "# Requirement ↔ Gherkin coverage (heuristic)",
        "",
        "This compares keywords and requirement-like lines to your Gherkin scenarios. "
        "It is **not** code-coverage or Playwright execution coverage.",
        "",
        "## Summary",
        "",
        f"- **Coverage ratio:** {cov.get('coverage_ratio', '—')}",
        f"- **Feature tokens (tracked):** {cov.get('feature_token_count', '—')}",
        f"- **Tokens reflected in Gherkin:** {cov.get('covered_token_count', '—')}",
        f"- **Scenario count:** {cov.get('scenario_count', '—')}",
        f"- **Assessment:** {cov.get('summary', '—')}",
        "",
    ]
    if cov.get("narrative"):
        lines.extend(["## Narrative (LLM)", "", cov["narrative"].strip(), ""])

    gaps = cov.get("likely_gaps") or []
    if gaps:
        lines.extend(["## Likely missing concepts (keywords)", ""])
        for g in gaps:
            lines.append(f"- {g}")
        lines.append("")

    weak = cov.get("uncovered_requirement_lines") or []
    if weak:
        lines.extend(["## Requirement lines with weak scenario overlap", ""])
        for w in weak:
            lines.append(
                f"- ({w.get('overlap_score', '?')}) {w.get('snippet', '')[:300]}"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
