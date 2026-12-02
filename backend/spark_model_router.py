"""Strict runtime model swap router with explicit allowlist and refusal rule."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

KNOWN_MODELS: dict[str, dict[str, str]] = {
    "gemini-3.8-live": {"provider": "gemini", "label": "GEMINI 3.8 LIVE"},
    "gemini-3.1-flash-live-preview": {"provider": "gemini", "label": "GEMINI 3.1 FLASH LIVE"},
    "openai/gpt-oss-20b": {"provider": "groq", "label": "GPT-OSS 20B"},
    "openrouter/auto": {"provider": "openrouter", "label": "OPENROUTER AUTO"},
    "meta-llama/llama-3.3-70b-instruct:free": {"provider": "openrouter", "label": "LLAMA 3.3 70B"},
    "claude-opus-5-5": {"provider": "anthropic", "label": "OPUS 5.5"},
    "claude-opus-5": {"provider": "anthropic", "label": "OPUS 5"},
    "claude-fable-5-1": {"provider": "anthropic", "label": "FABLE 5.1"},
    "claude-sonnet-5": {"provider": "anthropic", "label": "SONNET 5"},
    "claude-haiku-4-5": {"provider": "anthropic", "label": "HAIKU 4.5"},
}

SPOKEN_ALIASES: dict[str, str] = {
    "opus 5.5": "claude-opus-5-5",
    "opus5.5": "claude-opus-5-5",
    "opus 5": "claude-opus-5",
    "opus5": "claude-opus-5",
    "fable 5.1": "claude-fable-5-1",
    "fable5.1": "claude-fable-5-1",
    "sonnet 5": "claude-sonnet-5",
    "sonnet5": "claude-sonnet-5",
    "haiku": "claude-haiku-4-5",
    "haiku 4.5": "claude-haiku-4-5",
    "gemini 3.8": "gemini-3.8-live",
    "gemini 3.8 live": "gemini-3.8-live",
    "gemini 3.1": "gemini-3.1-flash-live-preview",
    "openrouter": "openrouter/auto",
}

_FAMILY_VERSION_RE = re.compile(r"\b(opus|fable|sonnet|haiku|gemini)\s*(\d+(?:[.\-]\d+)?)\b", re.I)


@dataclass(frozen=True)
class ModelResolution:
    ok: bool
    model_id: Optional[str]
    message: str


_DYNAMIC_MODELS: dict[str, dict[str, str]] = {}


def register_dynamic_models(model_ids: list[str], provider: str = "ollama") -> list[str]:
    """Merge runtime-discovered local models into the active model catalog."""
    added: list[str] = []
    for raw in model_ids:
        mid = (raw or "").strip()
        if mid and mid not in KNOWN_MODELS and mid not in _DYNAMIC_MODELS:
            _DYNAMIC_MODELS[mid] = {"provider": provider, "label": mid.upper()}
            added.append(mid)
    return added


def get_known_models() -> dict[str, dict[str, str]]:
    return {**KNOWN_MODELS, **_DYNAMIC_MODELS}


def format_model_chip(model_id: str) -> str:
    """Format model ID for display: 'claude-opus-5-5' -> 'OPUS 5.5'."""
    catalog = get_known_models()
    if model_id in catalog:
        return catalog[model_id]["label"]
    cleaned = re.sub(r"^claude-", "", model_id.strip(), flags=re.I)
    cleaned = re.sub(r"(?<=\d)-(?=\d)", ".", cleaned)
    return cleaned.replace("-", " ").upper()


def resolve_model_request(query: str, default_model: str = "gemini-3.8-live") -> ModelResolution:
    """Resolve exact model ID or spoken family+version; refuse unknown versions loudly."""
    catalog = get_known_models()
    text = (query or "").strip()
    lower = text.lower()
    if lower in ("default", "normal", "reset", "normal brain", "go back to your normal brain"):
        return ModelResolution(ok=True, model_id=default_model, message=f"Switched back to {format_model_chip(default_model)}.")

    if text in catalog:
        return ModelResolution(ok=True, model_id=text, message=f"Switched to {format_model_chip(text)}.")

    # Parse family + version first so near-misses like "opus 6" never fall back loosely.
    match = _FAMILY_VERSION_RE.search(lower)
    if match:
        family = match.group(1).lower()
        ver = match.group(2).replace(".", "-")
        if family == "gemini":
            candidate = f"gemini-{ver.replace('-', '.')}-live"
            if candidate not in catalog and ver == "3-1":
                candidate = "gemini-3.1-flash-live-preview"
        else:
            candidate = f"claude-{family}-{ver}"
        if candidate in catalog:
            return ModelResolution(ok=True, model_id=candidate, message=f"Switched to {format_model_chip(candidate)}.")
        return ModelResolution(
            ok=False,
            model_id=None,
            message=f"I don't have {family} {match.group(2)} yet, sir. Available: {', '.join(sorted(catalog))}.",
        )

    for alias, model_id in SPOKEN_ALIASES.items():
        if alias in lower:
            return ModelResolution(ok=True, model_id=model_id, message=f"Switched to {format_model_chip(model_id)}.")

    return ModelResolution(
        ok=False,
        model_id=None,
        message=f"I don't have that model yet, sir. Available: {', '.join(sorted(catalog))}.",
    )
