"""Heuristic feature-description quality checker for evaluation readiness."""

from __future__ import annotations

import re


def assess_feature_quality(feature_text: str) -> dict:
    text = feature_text.strip()
    low = text.lower()
    words = re.findall(r"\b\w+\b", text)

    has_acceptance = bool(
        re.search(r"acceptance criteria|ac:|given\s+.+\s+when\s+.+\s+then", low, flags=re.DOTALL)
    )
    has_error_states = bool(
        re.search(r"error|invalid|failure|reject|lock|timeout|exception|denied", low)
    )
    has_security_rules = bool(
        re.search(r"security|auth|authorization|permission|token|encrypt|xss|csrf|sql", low)
    )
    structured = bool(re.search(r"^\s*[-*]\s+", text, flags=re.MULTILINE)) or ("\n" in text)

    checks = {
        "length_ok": len(words) >= 120,
        "structured_format": structured,
        "acceptance_criteria_present": has_acceptance,
        "error_states_present": has_error_states,
        "security_rules_present": has_security_rules,
    }
    passed = sum(1 for v in checks.values() if v)
    score = round((passed / len(checks)) * 100, 1)
    suggestions: list[str] = []
    if not checks["length_ok"]:
        suggestions.append("Add more functional details (actors, preconditions, rules, limits).")
    if not checks["structured_format"]:
        suggestions.append("Use sections/bullets: Context, Acceptance Criteria, Error States, Security Rules.")
    if not checks["acceptance_criteria_present"]:
        suggestions.append("Add explicit acceptance criteria with measurable outcomes.")
    if not checks["error_states_present"]:
        suggestions.append("Add negative/error handling cases (invalid input, failed auth, retries, lockouts).")
    if not checks["security_rules_present"]:
        suggestions.append("Add security expectations (authorization, data protection, abuse prevention).")

    return {
        "score": score,
        "checks": checks,
        "suggestions": suggestions,
        "summary": "Strong" if score >= 85 else ("Moderate" if score >= 60 else "Needs improvement"),
    }

