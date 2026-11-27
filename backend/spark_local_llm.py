"""Local Ollama adapter for air-gapped inference (adapted from AEGIS / Brahma-sol)."""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx


class OllamaClient:
    """Minimal HTTP adapter for a local or authenticated Ollama endpoint."""

    def __init__(self, host: Optional[str] = None, api_key: Optional[str] = None, timeout: float = 15.0) -> None:
        raw = host if host is not None else os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        self.host = raw.rstrip("/")
        self.api_key = (api_key if api_key is not None else os.environ.get("OLLAMA_API_KEY", "")).strip()
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def health(self) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=min(self.timeout, 3.0)) as client:
                resp = client.get(f"{self.host}/api/tags", headers=self._headers())
            if resp.status_code != 200:
                return {"ok": False, "host": self.host, "models": []}
            models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
            return {"ok": True, "host": self.host, "models": models}
        except Exception:
            return {"ok": False, "host": self.host, "models": []}

    def chat(self, model: str, messages: list[dict[str, str]]) -> dict[str, Any]:
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{self.host}/api/chat",
                headers=self._headers(),
                json={"model": model, "messages": messages, "stream": False},
            )
        resp.raise_for_status()
        data = resp.json()
        return {
            "ok": True,
            "model": model,
            "content": data.get("message", {}).get("content", ""),
        }
