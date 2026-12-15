"""Configurable LLM adapter (Gemini / OpenAI) with strict tool-grounding and deterministic fallback."""

import json
from typing import Any

import httpx

from app.core.config import get_settings


def resolve_active_llm_provider() -> str:
    """Return active LLM provider only when an API key is actually configured."""
    settings = get_settings()
    pref = settings.llm_provider.strip().lower()
    if pref == "gemini" and settings.gemini_api_key:
        return "gemini"
    if pref == "openai" and settings.openai_api_key:
        return "openai"
    if pref == "deterministic_fallback":
        return "deterministic_fallback"
    if settings.gemini_api_key:
        return "gemini"
    if settings.openai_api_key:
        return "openai"
    return "deterministic_fallback"


def call_llm_json(
    *,
    system_prompt: str,
    user_prompt: str,
    image_base64: str | None = None,
    image_mime_type: str | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """Invoke configured LLM provider expecting JSON output; returns (parsed_json, provider_used)."""
    provider = resolve_active_llm_provider()
    settings = get_settings()
    if provider == "deterministic_fallback":
        return None, "deterministic_fallback"

    try:
        if provider == "gemini" and settings.gemini_api_key:
            parts: list[dict[str, Any]] = [{"text": f"{system_prompt}\n\n{user_prompt}"}]
            if image_base64 and image_mime_type:
                parts.append(
                    {
                        "inline_data": {
                            "mime_type": image_mime_type,
                            "data": image_base64,
                        }
                    }
                )
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                "gemini-2.5-flash:generateContent"
            )
            payload = {
                "contents": [{"parts": parts}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            }
            resp = httpx.post(
                url, headers={"x-goog-api-key": settings.gemini_api_key}, json=payload, timeout=15.0
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text), "gemini"

        if provider == "openai" and settings.openai_api_key:
            content: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
            if image_base64 and image_mime_type:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{image_mime_type};base64,{image_base64}"},
                    }
                )
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": content},
                    ],
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            return json.loads(text), "openai"
    except Exception:
        return None, "deterministic_fallback"

    return None, "deterministic_fallback"
