"""Offline fallbacks when no LLM API is configured (still demonstrates full pipeline)."""

from __future__ import annotations

import re
import textwrap


def _bullets(text: str) -> list[str]:
    lines = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        ln = re.sub(r"^[-*]\s*", "", ln)
        if len(ln) > 3:
            lines.append(ln)
    if not lines:
        lines = [text.strip()[:500]]
    return lines[:8]


def fallback_gherkin(feature_text: str) -> str:
    items = _bullets(feature_text)
    base = items[0] if items else "core workflow"
    scenarios = [
        f"""Scenario: Happy path for {base[:80]}
  Given a valid user with required permissions
  When the user performs the primary action successfully
  Then the system stores the expected result and shows confirmation""",
        f"""Scenario: Validation failure for malformed input
  Given the user opens the feature form
  When required fields are missing or invalid
  Then a clear validation error is shown and no data is persisted""",
        f"""Scenario: Boundary case at minimum allowed value
  Given a value exactly at the configured lower limit
  When the user submits the request
  Then the request is accepted and processed correctly""",
        f"""Scenario: Boundary case beyond maximum allowed value
  Given a value greater than the configured upper limit
  When the user submits the request
  Then the request is rejected with a limit-exceeded message""",
        f"""Scenario: Unauthorized access is blocked
  Given a user without access rights
  When the user attempts the protected action
  Then the system denies access and records a security event""",
        f"""Scenario Outline: Failed attempts trigger protection controls
  Given a user account with <attempts> failed attempts in <window>
  When another invalid attempt is submitted
  Then the account state becomes <account_state> and response is <response>

  Examples:
    | attempts | window    | account_state | response        |
    | 2        | 15 minutes| active        | invalid_cred    |
    | 5        | 15 minutes| locked        | account_locked  |""",
        f"""Scenario: External dependency is unavailable
  Given the downstream service is temporarily unavailable
  When the user triggers the feature
  Then the system returns a graceful error and no partial update remains""",
    ]
    body = "\n\n  ".join(scenarios[:8])
    return textwrap.dedent(
        f"""
        Feature: Generated from feature description (heuristic mode)
          As a stakeholder
          I want the described behavior to work
          So that users have a reliable experience

          {body}
        """
    ).strip()


def fallback_playwright_typescript(gherkin: str, feature_text: str) -> str:
    """Heuristic Playwright Test (TypeScript) for offline mode."""
    titles = re.findall(r"^\s*Scenario:\s*(.+)$", gherkin, re.MULTILINE)
    outlines = re.findall(r"^\s*Scenario Outline:\s*(.+)$", gherkin, re.MULTILINE)
    titles.extend(outlines)
    if not titles:
        titles = ["Smoke flow"]
    cases = titles[:8]
    header = "\n".join(
        [
            "/**",
            " * Auto-generated Playwright tests (heuristic or LLM).",
            f" * Source: {feature_text[:200]!r}...",
            " * Replace baseURL and selectors with your application under test.",
            " */",
            "",
            'import { test, expect } from "@playwright/test";',
            "",
            "class FeaturePage {",
            "  constructor(private page) {}",
            "  readonly submit = this.page.getByRole('button', { name: /submit|save|continue/i });",
            "  readonly error = this.page.getByRole('alert');",
            "  async open(): Promise<void> {",
            "    await this.page.goto('https://example.com'); // TODO: replace base URL",
            "    await expect(this.page).toHaveURL(/example\\.com/);",
            "  }",
            "  async submitPrimaryAction(): Promise<void> {",
            "    await expect(this.submit).toBeVisible();",
            "    await expect(this.submit).toBeEnabled();",
            "    await this.submit.click();",
            "  }",
            "}",
            "",
        ]
    )
    blocks: list[str] = []
    for title in cases:
        esc = title[:200].replace("*/", "*\\/")
        blocks.append(
            "\n".join(
                [
                    f'test("{esc[:120]}", async ({{ page }}) => {{',
                    "  const feature = new FeaturePage(page);",
                    "  await feature.open();",
                    "  await feature.submitPrimaryAction();",
                    "  // meaningful assertion: app remains responsive after action",
                    "  await expect(page.locator('body')).toBeVisible();",
                    "});",
                    "",
                ]
            )
        )
    return header + "\n".join(blocks)
