"""Uniform InferenceEngine abstraction and automatic failover chain (adapted from OpenJarvis)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Optional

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
        models = self.list_models()
        chosen = model or (models[0] if models else self.default_model)
        return self.client.chat(chosen, messages)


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


class FailoverRouter:
    """Executes inference across an ordered engine chain with automatic failover."""

    def __init__(self, engines: list[InferenceEngine]) -> None:
        self.engines = list(engines)

    def generate(self, messages: list[dict[str, Any]], model: Optional[str] = None) -> dict[str, Any]:
        errors: list[str] = []
        for idx, engine in enumerate(self.engines):
            t0 = time.monotonic()
            try:
                status = engine.health()
                if not status.get("ok"):
                    errors.append(f"{engine.name}: unhealthy")
                    continue
                res = engine.generate(messages, model=model)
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
                errors.append(f"{engine.name}: {exc}")
        return {"ok": False, "error": "; ".join(errors) or "No inference engines available."}
