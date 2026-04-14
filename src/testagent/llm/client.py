"""OpenAI-compatible chat; supports Ollama via openai_base_url."""

from __future__ import annotations

from typing import Any

import httpx

from testagent.config import settings


def has_llm() -> bool:
    return bool(
        settings.openrouter_api_key or settings.openai_api_key or settings.ollama_base_url
    )


def _resolve_endpoint() -> tuple[str, str]:
    """Return (base_url_without trailing slash, api_key)."""
    if settings.openrouter_api_key:
        return settings.openrouter_base_url.rstrip("/"), settings.openrouter_api_key
    if settings.ollama_base_url:
        return settings.ollama_base_url.rstrip("/") + "/v1", settings.openai_api_key or "ollama"
    return settings.openai_base_url.rstrip("/"), settings.openai_api_key or ""


async def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    response_format_json: bool = False,
) -> str:
    base, key = _resolve_endpoint()
    if not key:
        raise RuntimeError("No LLM configured")

    url = f"{base}/chat/completions"
    body: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": temperature,
    }
    if response_format_json:
        body["response_format"] = {"type": "json_object"}

    headers: dict[str, str] = {"Authorization": f"Bearer {key}"}
    if settings.openrouter_api_key:
        if settings.openrouter_http_referer:
            headers["HTTP-Referer"] = settings.openrouter_http_referer
        if settings.openrouter_app_title:
            headers["X-Title"] = settings.openrouter_app_title
    async with httpx.AsyncClient(timeout=120.0) as client:
        r = await client.post(url, json=body, headers=headers)
        r.raise_for_status()
        data = r.json()
    return data["choices"][0]["message"]["content"]


def chat_completion_sync(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    response_format_json: bool = False,
) -> str:
    import asyncio

    return asyncio.run(
        chat_completion(messages, temperature=temperature, response_format_json=response_format_json)
    )
