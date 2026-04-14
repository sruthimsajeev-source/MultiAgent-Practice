"""Fetch Jira issue text via REST API v3 (Cloud-compatible)."""

from __future__ import annotations

import base64
from typing import Any

import httpx

from testagent.config import settings


def jira_configured() -> bool:
    return bool(settings.jira_host and settings.jira_email and settings.jira_api_token)


def _adf_to_plain(node: Any) -> str:
    """Extract plain text from Atlassian Document Format (ADF)."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        parts: list[str] = []
        for item in node:
            t = _adf_to_plain(item)
            if t:
                parts.append(t)
        return "\n".join(parts) if parts and any("\n" in p for p in parts) else " ".join(parts)
    if isinstance(node, dict):
        if "text" in node:
            return str(node["text"])
        content = node.get("content")
        if content:
            block = _adf_to_plain(content)
            if node.get("type") in ("paragraph", "heading", "listItem", "blockquote"):
                return block + "\n"
            return block
        return ""
    return ""


def _field_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and value.get("type") == "doc":
        return _adf_to_plain(value).strip()
    return str(value)


async def fetch_jira_issue_as_feature_text(issue_key: str) -> str:
    if not jira_configured():
        raise RuntimeError(
            "Jira is not configured. Set JIRA_HOST, JIRA_EMAIL, and JIRA_API_TOKEN in .env"
        )

    host = settings.jira_host.rstrip("/")
    key = issue_key.strip().upper()
    fields = ["summary", "description", "issuetype", "status"]
    if settings.jira_acceptance_criteria_field:
        fields.append(settings.jira_acceptance_criteria_field)

    url = f"{host}/rest/api/3/issue/{key}"
    params = {"fields": ",".join(fields)}

    raw = f"{settings.jira_email}:{settings.jira_api_token}".encode()
    auth = base64.b64encode(raw).decode()
    headers = {
        "Authorization": f"Basic {auth}",
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.get(url, headers=headers, params=params)
        r.raise_for_status()
        data = r.json()

    fields_d = data.get("fields") or {}
    summary = fields_d.get("summary") or ""
    desc = _field_to_text(fields_d.get("description"))
    it = fields_d.get("issuetype") or {}
    issue_type = it.get("name", "") if isinstance(it, dict) else str(it)
    st = fields_d.get("status") or {}
    status_name = st.get("name", "") if isinstance(st, dict) else str(st)

    extra_parts: list[str] = []
    if settings.jira_acceptance_criteria_field:
        ac = fields_d.get(settings.jira_acceptance_criteria_field)
        ac_text = _field_to_text(ac)
        if ac_text:
            extra_parts.append("Acceptance criteria (from Jira):\n" + ac_text)

    lines = [
        f"Jira issue: {key}",
        f"Issue type: {issue_type}",
        f"Status: {status_name}",
        "",
        "Summary:",
        summary,
        "",
        "Description:",
        desc or "(no description)",
    ]
    if extra_parts:
        lines.extend(["", *extra_parts])

    return "\n".join(lines).strip()


def fetch_jira_issue_as_feature_text_sync(issue_key: str) -> str:
    import asyncio

    return asyncio.run(fetch_jira_issue_as_feature_text(issue_key))
