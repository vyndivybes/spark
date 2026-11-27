"""OpenRouter multi-model client with rate-limit cooldowns (adapted from Brahma-sol)."""

from __future__ import annotations

import os
import time
from typing import Any, Optional

import httpx

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
FREE_TEXT_MODELS = [
    "openrouter/auto",
    "meta-llama/llama-3.3-70b-instruct:free",
    "mistralai/mistral-small-3.1:free",
    "google/gemma-2-9b-it:free",
]
RATE_LIMIT_COOLDOWN_SEC = 60.0


class OpenRouterClient:
    """Lightweight async/sync OpenRouter client with per-model cooldown tracking."""

    def __init__(self, api_key: Optional[str] = None, timeout: float = 20.0) -> None:
        self.api_key = (api_key if api_key is not None else os.environ.get("OPENROUTER_API_KEY", "")).strip()
        self.timeout = timeout
        self._rate_limited: dict[str, float] = {}

    def configured(self) -> bool:
        return bool(self.api_key)

    def is_rate_limited(self, model: str, now: Optional[float] = None) -> bool:
        ts = self._rate_limited.get(model)
        if ts is None:
            return False
        current = time.time() if now is None else now
        if current - ts > RATE_LIMIT_COOLDOWN_SEC:
            self._rate_limited.pop(model, None)
            return False
        return True

    def mark_rate_limited(self, model: str, now: Optional[float] = None) -> None:
        self._rate_limited[model] = time.time() if now is None else now

    def available_models(self, models: Optional[list[str]] = None) -> list[str]:
        candidates = models or FREE_TEXT_MODELS
        return [m for m in candidates if not self.is_rate_limited(m)]

    def chat(
        self,
        messages: list[dict[str, Any]],
        models: Optional[list[str]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        if not self.configured():
            raise PermissionError("OPENROUTER_API_KEY is not configured.")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/spark-workstation",
            "X-Title": "SPARK",
        }
        last_error = "All OpenRouter models are currently rate-limited."
        for model in self.available_models(models):
            payload = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(OPENROUTER_API_URL, headers=headers, json=payload)
            if resp.status_code == 429:
                self.mark_rate_limited(model)
                last_error = f"Rate limited on {model}"
                continue
            resp.raise_for_status()
            data = resp.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return {"ok": True, "model": model, "content": content}
        return {"ok": False, "error": last_error}
