
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_trace_learning import (
    TraceStore,
    LearningEngine,
    policy_latency_smallest,
)


def test_identical_timestamp_preserves_every_trace(tmp_path):
    store = TraceStore(tmp_path, clock=lambda: 1000.0)

    keys = [
        store.capture(
            "research",
            "ollama-local",
            "synthetic qualification",
            600,
            success=True
        )["key"]
        for _ in range(120)
    ]

    rows = store.labeled(limit=500)

    assert len(set(keys)) == 120
    assert len(rows) == 120
    assert {row["key"] for row in rows} == set(keys)


def test_pending_and_labeled_traces_do_not_overwrite(tmp_path):
    store = TraceStore(tmp_path, clock=lambda: 1000.0)

    pending = store.capture(
        "research", "ollama-local", "same", 600
    )

    measured = store.capture(
        "research", "ollama-local", "same", 600,
        success=True
    )

    assert pending["key"] != measured["key"]

    store.label(pending["key"], success=False)

    rows = {
        row["key"]: row for row in store.labeled()
    }

    assert len(rows) == 2
    assert rows[pending["key"]]["success"] == 0
    assert rows[measured["key"]]["success"] == 1


def test_repeated_candidate_preserves_history(tmp_path):
    store = TraceStore(tmp_path)

    for i in range(60):
        store.capture(
            "research",
            "ollama-local",
            f"synthetic-{i}",
            600,
            success=True
        )

    engine = LearningEngine(
        store, clock=lambda: 1000.0
    )

    first = engine.propose(
        "latency-policy",
        policy_latency_smallest,
        "research"
    )

    second = engine.propose(
        "latency-policy",
        policy_latency_smallest,
        "research"
    )

    assert first["key"] != second["key"]

    assert {row["key"] for row in engine.candidates()} == {
        first["key"], second["key"]
    }
