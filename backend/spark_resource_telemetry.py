"""Resource-aware telemetry tracking latency, character volume, and estimated cost."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class TurnMetric:
    engine: str
    model: str
    latency_ms: float
    prompt_chars: int
    response_chars: int
    estimated_cost_usd: float
    ok: bool


class ResourceTelemetryTracker:
    """Bounded in-memory tracker for latency, throughput, and cost telemetry."""

    def __init__(self, max_entries: int = 200) -> None:
        self._entries: deque[TurnMetric] = deque(maxlen=max_entries)

    def record(
        self,
        engine: str,
        model: str,
        latency_ms: float,
        prompt_chars: int = 0,
        response_chars: int = 0,
        estimated_cost_usd: float = 0.0,
        ok: bool = True,
    ) -> TurnMetric:
        metric = TurnMetric(
            engine=engine,
            model=model,
            latency_ms=round(float(latency_ms), 2),
            prompt_chars=int(prompt_chars),
            response_chars=int(response_chars),
            estimated_cost_usd=round(float(estimated_cost_usd), 6),
            ok=bool(ok),
        )
        self._entries.append(metric)
        return metric

    def summary(self) -> dict[str, Any]:
        total = len(self._entries)
        if total == 0:
            return {
                "turns": 0,
                "success_rate": 1.0,
                "avg_latency_ms": 0.0,
                "total_estimated_cost_usd": 0.0,
                "recent": [],
            }
        successes = sum(1 for e in self._entries if e.ok)
        avg_lat = round(sum(e.latency_ms for e in self._entries) / total, 2)
        total_cost = round(sum(e.estimated_cost_usd for e in self._entries), 6)
        return {
            "turns": total,
            "success_rate": round(successes / total, 4),
            "avg_latency_ms": avg_lat,
            "total_estimated_cost_usd": total_cost,
            "recent": [asdict(e) for e in list(self._entries)[-10:]],
        }


GLOBAL_TELEMETRY = ResourceTelemetryTracker()
