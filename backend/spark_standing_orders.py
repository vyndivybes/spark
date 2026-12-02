"""Standing-order vs. dial intent classifier and urgent-line cooldown guard."""

from __future__ import annotations

import re
import time
from typing import Literal, Optional

CallIntent = Literal["standing_order", "call_me_now", "call_business", "nothing"]

_STANDING_PATTERNS = (
    re.compile(r"\b(?:only\s+)?(?:call|ring|bug)\s+me\s+(?:only\s+)?(?:if|when|unless|for)\b", re.I),
    re.compile(r"\b(?:don't|do\s+not|never)\s+call\s+me\b", re.I),
    re.compile(r"\bcall\s+me\s+only\s+(?:if|when|for)\b", re.I),
)

_NON_DIAL_NOUN_PATTERNS = (
    re.compile(r"\b(?:i\s+have|got|on|in|schedule|join|have)\s+a\s+call\b", re.I),
    re.compile(r"\bmissed\s+(?:a\s+)?call\b", re.I),
)

_CALL_ME_NOW_RE = re.compile(r"^(?:hey\s+jarvis[,:\s]+|jarvis[,:\s]+|spark[,:\s]+|please\s+)?(?:call|ring)\s+me(?:\s+now)?[.!?]?$", re.I)
_CALL_BUSINESS_RE = re.compile(r"\b(?:call|ring)\s+(?:the\s+|my\s+)?(?!me\b)[a-z0-9][a-z0-9\s'&-]{1,40}$", re.I)


def classify_call_intent(text: str) -> CallIntent:
    """Distinguish 'call me' from 'call me if' and non-dialing nouns."""
    cleaned = (text or "").strip()
    if not cleaned:
        return "nothing"

    # Standing orders take precedence over all dial routes.
    if any(p.search(cleaned) for p in _STANDING_PATTERNS):
        return "standing_order"

    if any(p.search(cleaned) for p in _NON_DIAL_NOUN_PATTERNS):
        return "nothing"

    if _CALL_ME_NOW_RE.match(cleaned):
        return "call_me_now"

    if _CALL_BUSINESS_RE.search(cleaned):
        return "call_business"

    return "nothing"


def standing_order_ack(text: str) -> str:
    """Return a context-aware one-line acknowledgement for a standing order."""
    lower = (text or "").lower()
    if "meeting" in lower:
        return "Very good, sir. Have a good meeting, I'll only ring you if it can't wait."
    if any(w in lower for w in ("bed", "sleep", "night")):
        return "Sleep well, sir. I'll only ring you for an emergency."
    return "I'll hold the fort, sir."


class StandingOrderState:
    """Tracks armed urgent line and enforces a 10-minute cooldown between rings."""

    def __init__(self, cooldown_seconds: float = 600.0) -> None:
        self.armed = False
        self.context_ack = ""
        self.cooldown_seconds = float(cooldown_seconds)
        self._last_ring_at: Optional[float] = None

    def arm(self, text: str) -> str:
        self.armed = True
        self.context_ack = standing_order_ack(text)
        return self.context_ack

    def disarm(self) -> None:
        self.armed = False
        self.context_ack = ""

    def can_ring_urgent(self, now: Optional[float] = None) -> bool:
        if not self.armed:
            return False
        current = time.monotonic() if now is None else float(now)
        if self._last_ring_at is not None and (current - self._last_ring_at) < self.cooldown_seconds:
            return False
        return True

    def record_ring(self, now: Optional[float] = None) -> None:
        self._last_ring_at = time.monotonic() if now is None else float(now)
