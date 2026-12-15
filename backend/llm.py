"""Provider-neutral JSON completion. Engine code receives an LLMFn and never imports a provider."""
import json
import logging
import os
from typing import Callable, TypeVar

import httpx
from pydantic import BaseModel

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

# (system_prompt, user_prompt, output_model) -> validated instance, or None on any failure.
LLMFn = Callable[[str, str, type[T]], T | None]

ANTHROPIC_MODEL = "claude-sonnet-5-5"
OPENAI_MODEL = "gpt-6.1-terra"
GEMINI_MODEL = "gemini-3.8-flash"
MAX_TOKENS = 4096
TIMEOUT_SECONDS = 90


def extract_json(text: str) -> str:
    """The outermost {...} in a reply, so code fences or a stray sentence around it do no harm."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("reply has no JSON object")
    return text[start : end + 1]


def _anthropic(client: httpx.Client, key: str, model: str, system: str, user: str) -> str:
    resp = client.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        json={"model": model, "max_tokens": MAX_TOKENS, "system": system,
              "messages": [{"role": "user", "content": user}]},
    )
    resp.raise_for_status()
    return "".join(block["text"] for block in resp.json()["content"] if block["type"] == "text")


def _openai(client: httpx.Client, key: str, model: str, system: str, user: str) -> str:
    resp = client.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _gemini(client: httpx.Client, key: str, model: str, system: str, user: str) -> str:
    resp = client.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key},
        json={"systemInstruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"responseMimeType": "application/json"}},
    )
    resp.raise_for_status()
    return "".join(part.get("text", "") for part in resp.json()["candidates"][0]["content"]["parts"])


PROVIDERS = [
    ("ANTHROPIC_API_KEY", _anthropic, ANTHROPIC_MODEL),
    ("OPENAI_API_KEY", _openai, OPENAI_MODEL),
    ("GEMINI_API_KEY", _gemini, GEMINI_MODEL),
]


def get_llm(client: httpx.Client | None = None) -> LLMFn | None:
    """Return a client for whichever of ANTHROPIC/OPENAI/GEMINI_API_KEY is set, else None."""
    for env, call, default_model in PROVIDERS:
        key = os.environ.get(env)
        if not key:
            continue
        model = os.environ.get("LLM_MODEL") or default_model
        http = client or httpx.Client(timeout=TIMEOUT_SECONDS)

        def complete(system: str, user: str, model_cls: type[T]) -> T | None:
            schema = json.dumps(model_cls.model_json_schema())
            system_json = f"{system}\n\nReply with one JSON object, and nothing else, that matches this JSON Schema:\n{schema}"
            try:
                return model_cls.model_validate_json(extract_json(call(http, key, model, system_json, user)))
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
                provider = env.removesuffix("_API_KEY").lower()
                log.warning("%s completion with %s failed: %s: %.300s", provider, model, type(exc).__name__, exc)
                return None

        return complete
    return None
