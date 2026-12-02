"""Local Ollama adapter for air-gapped inference (adapted from AEGIS / Brahma-sol)."""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx


class OllamaClient:
    """Minimal HTTP adapter for a local or authenticated Ollama endpoint."""

    def __init__(self, host: Optional[str] = None, api_key: Optional[str] = None, timeout: Optional[float] = None) -> None:
        raw = host if host is not None else os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        self.host = raw.rstrip("/")
        self.api_key = (api_key if api_key is not None else os.environ.get("OLLAMA_API_KEY", "")).strip()
        if timeout is None:
            try:
                timeout = float(os.environ.get("SPARK_OLLAMA_TIMEOUT", "60.0"))
            except ValueError:
                timeout = 60.0
        self.timeout = max(1.0, float(timeout))

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def health(self) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=min(self.timeout, 3.0)) as client:
                resp = client.get(f"{self.host}/api/tags", headers=self._headers())
            if resp.status_code != 200:
                return {"ok": False, "host": self.host, "models": []}
            entries = resp.json().get("models", [])
            models = [item["name"] for item in entries if item.get("name")]
            revisions = {item["name"]: item["digest"] for item in entries
                         if item.get("name") and item.get("digest")}
            return {"ok": True, "host": self.host, "models": models, "revisions": revisions}
        except Exception:
            return {"ok": False, "host": self.host, "models": []}

    def chat(self, model: str, messages: list[dict[str, str]], *, response_format: Any = None, options: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": model, "messages": messages, "stream": False, "think": False}
        if response_format is not None:
            payload["format"] = response_format
        if options:
            payload["options"] = options
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{self.host}/api/chat",
                headers=self._headers(),
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        return {
            "ok": True,
            "model": model,
            "reported_model": data.get("model"),
            "content": data.get("message", {}).get("content", ""),
        }
