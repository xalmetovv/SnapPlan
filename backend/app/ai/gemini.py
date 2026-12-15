"""A thin Gemini client: one prompt in, one validated pydantic object out."""
import base64
import logging
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..config import get_settings
from ..metrics import AI_CALLS, AI_FALLBACKS, AI_SECONDS

log = logging.getLogger("snapplan.ai")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
T = TypeVar("T", bound=BaseModel)


class AIUnavailable(Exception):
    """Gemini gave nothing usable; the caller switches to its fallback."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason  # not_configured | quota | error | invalid


def ask(operation: str, prompt: str, schema: type[T], image: bytes | None = None,
        mime: str = "image/png") -> T:
    try:
        return _ask(operation, prompt, schema, image, mime)
    except AIUnavailable as exc:
        AI_FALLBACKS.labels(operation, exc.reason).inc()
        raise


def _ask(operation, prompt, schema, image, mime):
    settings = get_settings()
    if not settings.gemini_api_key:
        raise AIUnavailable("not_configured")

    parts: list[dict] = [{"text": prompt}]
    if image is not None:
        parts.insert(0, {"inlineData": {"mimeType": mime, "data": base64.b64encode(image).decode()}})
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema.model_json_schema(),
        },
    }

    reason = "error"
    for attempt in range(2):
        started = time.monotonic()
        try:
            response = httpx.post(
                URL.format(model=settings.gemini_model), json=body,
                headers={"x-goog-api-key": settings.gemini_api_key},
                timeout=settings.gemini_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            reason = "error"
            log.warning("gemini %s: %s", operation, type(exc).__name__)
        else:
            if response.status_code == 429:
                AI_CALLS.labels(operation, "quota").inc()
                log.warning("gemini %s: quota or rate limit hit", operation)
                raise AIUnavailable("quota")
            if response.status_code == 200:
                try:
                    answer = response.json()["candidates"][0]["content"]["parts"]
                    text = "".join(p.get("text", "") for p in answer if not p.get("thought"))
                    result = schema.model_validate_json(text)
                except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
                    reason = "invalid"
                    log.warning("gemini %s: unusable answer (%s)", operation, type(exc).__name__)
                else:
                    AI_CALLS.labels(operation, "ok").inc()
                    AI_SECONDS.labels(operation).observe(time.monotonic() - started)
                    return result
            else:
                reason = "error"
                log.warning("gemini %s: HTTP %s %s", operation, response.status_code,
                            response.text[:300])
                if response.status_code < 500:  # bad key or request: a retry cannot help
                    AI_CALLS.labels(operation, "error").inc()
                    raise AIUnavailable("error")
        AI_SECONDS.labels(operation).observe(time.monotonic() - started)
        AI_CALLS.labels(operation, reason).inc()
        if attempt == 0:
            time.sleep(1)
    raise AIUnavailable(reason)
