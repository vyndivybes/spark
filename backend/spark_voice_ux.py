"""Voice-first UX helpers: spoken brevity prompt, progress heartbeat, and silence watchdog."""

from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable, Optional

SPOKEN_CONCISE_INSTRUCTION = (
    "Voice-first mode: reply naturally in 1 to 2 short spoken sentences (around 25 words max). "
    "Avoid robotic filler ('I must reiterate', 'As an AI', 'Consider it noted'), "
    "and never read raw file paths, URLs, IDs, or markdown bullet lists aloud; "
    "keep detailed output on screen."
)


class SilenceWatchdog:
    """Tracks conversation activity and triggers auto-disconnect after idle silence."""

    def __init__(self, timeout_seconds: float = 120.0, now: Optional[float] = None) -> None:
        self.timeout_seconds = float(timeout_seconds)
        self.last_activity = time.monotonic() if now is None else float(now)

    def touch(self, now: Optional[float] = None) -> None:
        self.last_activity = time.monotonic() if now is None else float(now)

    def should_disconnect(self, now: Optional[float] = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        return (current - self.last_activity) >= self.timeout_seconds


async def run_with_heartbeat(
    coro: Awaitable,
    on_heartbeat: Callable[[str], Awaitable[None]],
    delay_seconds: float = 5.0,
    message: str = "Still on it.",
):
    """Await coro and emit a single spoken heartbeat if it runs past delay_seconds."""
    task = asyncio.ensure_future(coro)
    done, _ = await asyncio.wait({task}, timeout=delay_seconds)
    if not done:
        await on_heartbeat(message)
        return await task
    return task.result()
