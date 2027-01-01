from dataclasses import dataclass
import json
import logging
import re
from typing import Any

from openai import OpenAI

from app.core.config import settings


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AIClientConfig:
    provider: str  # "gemini" | "openai" | "offline"
    model: str
    api_key: str | None = None
    base_url: str | None = None


def resolve_ai_config() -> AIClientConfig:
    requested = (settings.AI_PROVIDER or "auto").strip().lower()

    if requested == "offline":
        return AIClientConfig(provider="offline", model="deterministic-v1")

    if requested == "gemini":
        if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
            return AIClientConfig(
                provider="gemini",
                model=settings.GEMINI_MODEL,
                api_key=settings.GEMINI_API_KEY.strip(),
                base_url=settings.GEMINI_BASE_URL,
            )
        return AIClientConfig(provider="offline", model="deterministic-v1")

    if requested == "openai":
        if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
            return AIClientConfig(
                provider="openai",
                model=settings.OPENAI_MODEL,
                api_key=settings.OPENAI_API_KEY.strip(),
                base_url=None,
            )
        return AIClientConfig(provider="offline", model="deterministic-v1")

    # Auto mode: prefer OpenAI if configured, otherwise Gemini if configured
    if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
        return AIClientConfig(
            provider="openai",
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY.strip(),
            base_url=None,
        )

    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        return AIClientConfig(
            provider="gemini",
            model=settings.GEMINI_MODEL,
            api_key=settings.GEMINI_API_KEY.strip(),
            base_url=settings.GEMINI_BASE_URL,
        )

    return AIClientConfig(provider="offline", model="deterministic-v1")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("LLM did not return a JSON object")
    return parsed


def generate_json_completion(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.2,
    timeout: float = 45.0,
) -> tuple[dict[str, Any], AIClientConfig] | None:
    """Call configured Gemini/OpenAI endpoint and return (json_dict, config).

    Returns None when running offline or if the upstream AI call fails, so
    callers can fall back gracefully without breaking core workflows.
    """
    config = resolve_ai_config()
    if config.provider == "offline" or not config.api_key:
        return None

    try:
        client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=timeout,
            max_retries=1,
        )
        response = client.chat.completions.create(
            model=config.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or ""
        return _extract_json_object(content), config
    except Exception as exc:
        logger.warning("AI call failed (%s/%s): %s", config.provider, config.model, exc)
        return None
