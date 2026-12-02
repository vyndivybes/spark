"""Speakable phone text formatting, busy opener scripts, and delivery deduplication."""

from __future__ import annotations

import re

_CURRENCY_RE = re.compile(r"\$([0-9][0-9,]*(?:\.\d+)?)")
_PHONE_RE = re.compile(r"\+?1?[\s.-]?\(?(\d{3})\)?[\s.-]?(\d{3})[\s.-]?(\d{4})")


def to_speakable(text: str) -> str:
    """Normalize currency, phone numbers, and markdown symbols for spoken output."""
    cleaned = (text or "").strip()
    cleaned = _CURRENCY_RE.sub(lambda m: f"{m.group(1)} dollars", cleaned)
    cleaned = _PHONE_RE.sub(lambda m: f"{m.group(1)} {m.group(2)} {m.group(3)}", cleaned)
    cleaned = re.sub(r"[*_`#]+", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def busy_opener_script(headline: str, facts: list[str], is_busy: bool = False) -> str:
    """Headline-first phone script that respects a user who is in a meeting."""
    clean_headline = to_speakable(headline)
    tight_facts = " ".join(to_speakable(f) for f in facts[:2] if f and f.strip())
    if is_busy:
        opener = "Terribly sorry to interrupt, sir. One urgent matter and I'll let you go."
        return f"{opener} {clean_headline}. {tight_facts}".strip()
    return f"Good day, sir. {clean_headline}. {tight_facts}".strip()


class CallDeliveryTracker:
    """Prevents duplicate desk-card or Telegram delivery for the same card_id."""

    def __init__(self) -> None:
        self._delivered: set[str] = set()

    def claim(self, card_id: str) -> bool:
        key = (card_id or "").strip()
        if not key or key in self._delivered:
            return False
        self._delivered.add(key)
        return True

    def was_delivered(self, card_id: str) -> bool:
        return (card_id or "").strip() in self._delivered
