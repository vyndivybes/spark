"""Uniform InferenceEngine abstraction and automatic failover chain (adapted from OpenJarvis)."""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from typing import Any, Optional
from urllib.parse import urlsplit

import httpx

from spark_local_llm import OllamaClient
from spark_openrouter import OpenRouterClient


class InferenceEngine(ABC):
    name: str

    @abstractmethod
    def health(self) -> dict[str, Any]:
        """Return {'ok': bool, ...}."""

    @abstractmethod
    def list_models(self) -> list[str]:
        """Return available model IDs."""

    @abstractmethod
    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        """Return {'ok': bool, 'model': str, 'content': str}."""


class OllamaEngine(InferenceEngine):
    name = "ollama"

    def __init__(self, client: Optional[OllamaClient] = None, default_model: str = "llama3.2:3b") -> None:
        self.client = client or OllamaClient()
        self.default_model = default_model

    def health(self) -> dict[str, Any]:
        return self.client.health()

    def list_models(self) -> list[str]:
        return list(self.client.health().get("models") or [])

    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        inventory = self.client.health()
        models = inventory.get("models") or []
        chosen = model or (models[0] if models else self.default_model)
        chat_kwargs: dict[str, Any] = {}
        if kwargs.get("response_format") is not None:
            chat_kwargs["response_format"] = kwargs["response_format"]
        if kwargs.get("options"):
            chat_kwargs["options"] = kwargs["options"]
        result = self.client.chat(chosen, messages, **chat_kwargs) if chat_kwargs else self.client.chat(chosen, messages)
        host = urlsplit(inventory.get("host", ""))
        revision = (inventory.get("revisions") or {}).get(chosen)
        if (result.get("ok") and revision and result.get("reported_model") == chosen
                and host.scheme == "http" and host.hostname in {"127.0.0.1", "::1"}
                and host.username is None and host.password is None):
            after = self.client.health()
            if (after.get("revisions") or {}).get(chosen) == revision:
                return {**result, "model_revision": revision, "revision_status": "attested"}
        if result.get("ok"):
            return {**result, "revision_status": "missing_or_unverified"}
        return result


class OpenRouterEngine(InferenceEngine):
    name = "openrouter"

    def __init__(self, client: Optional[OpenRouterClient] = None) -> None:
        self.client = client or OpenRouterClient()

    def health(self) -> dict[str, Any]:
        return {"ok": self.client.configured(), "models": self.client.available_models()}

    def list_models(self) -> list[str]:
        return self.client.available_models()

    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        models = [model] if model else None
        return self.client.chat(messages, models=models)


class OpenAICodexEngine(InferenceEngine):
    """Owner-authorized OpenAI/Codex cloud engine with pinned snapshot attribution."""

    name = "openai_codex"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")).strip()
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.default_model = default_model or os.environ.get("SPARK_CLOUD_MODEL", "gpt-4.1-mini")
        self.timeout = max(1.0, float(timeout))

    def health(self) -> dict[str, Any]:
        return {
            "ok": bool(self.api_key),
            "host": self.base_url,
            "models": [self.default_model] if self.api_key else [],
            "cloud": True,
        }

    def list_models(self) -> list[str]:
        return [self.default_model] if self.api_key else []

    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        if not self.api_key:
            return {"ok": False, "error": "OPENAI_API_KEY not configured"}
        chosen = model or self.default_model
        payload: dict[str, Any] = {"model": chosen, "messages": messages}
        opts = kwargs.get("options") or {}
        if "temperature" in opts:
            payload["temperature"] = opts["temperature"]
        if "num_predict" in opts:
            payload["max_tokens"] = opts["num_predict"]
        if kwargs.get("response_format") is not None:
            rf = kwargs["response_format"]
            if isinstance(rf, dict) and rf.get("type") == "object":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "spark_route", "strict": True, "schema": rf},
                }
            else:
                payload["response_format"] = rf
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        reported_model = str(data.get("model") or chosen)
        content = ""
        choices = data.get("choices") or []
        if choices and isinstance(choices[0], dict):
            content = str((choices[0].get("message") or {}).get("content") or "")
        return {
            "ok": True,
            "model": chosen,
            "reported_model": reported_model,
            "model_revision": reported_model,
            "revision_status": "provider_snapshot",
            "content": content,
            "usage": data.get("usage") or {},
        }


class FailoverRouter:
    """Executes inference across an ordered engine chain with automatic failover."""

    def __init__(self, engines: list[InferenceEngine]) -> None:
        self.engines = list(engines)

    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        errors: list[str] = []
        for idx, engine in enumerate(self.engines):
            t0 = time.monotonic()
            try:
                status = engine.health()
                if not status.get("ok"):
                    errors.append(f"{engine.name}: unhealthy")
                    continue
                res = engine.generate(messages, model=model, **kwargs)
                if res.get("ok"):
                    latency_ms = round((time.monotonic() - t0) * 1000.0, 2)
                    return {
                        **res,
                        "engine": engine.name,
                        "latency_ms": latency_ms,
                        "fallback_used": idx > 0,
                    }
                errors.append(f"{engine.name}: {res.get('error', 'failed')}")
            except Exception as exc:
                detail = str(exc).strip()
                reason = f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__
                errors.append(f"{engine.name}: {reason}")
        combined = "; ".join(errors) or "No inference engines available."
        return {
            "ok": False,
            "error": combined,
            "failure_kind": "provider_failure",
            "failure_reason": combined,
            "provider_errors": errors,
        }
