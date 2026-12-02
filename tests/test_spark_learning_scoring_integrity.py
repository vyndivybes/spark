
import sys
import itertools
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_trace_learning import (
    TraceStore,
    LearningEngine,
    LearningError,
    policy_latency_smallest,
)

BASE = "ollama-local"
ALT = "llamacpp-local"


def build_engine(
    root, *,
    heldout_alt=True,
    heldout_base=False,
    train_base=False,
    omit_heldout_alt=False
):
    clock = itertools.count(1000)
    store = TraceStore(root, clock=lambda: float(next(clock)))

    # First chronological quarter: independent held-out evidence.
    for i in range(20):
        model = BASE if omit_heldout_alt or i % 2 == 0 else ALT
        store.capture(
            "research", model, f"heldout-{i}",
            100 if model == BASE else 500,
            success=heldout_base if model == BASE else heldout_alt
        )

    # Remaining observations: training evidence.
    for i in range(60):
        model = BASE if i % 2 == 0 else ALT
        store.capture(
            "research", model, f"train-{i}",
            300 if model == BASE else 100,
            success=train_base if model == BASE else True
        )

    return LearningEngine(store)


def propose(engine):
    return engine.propose(
        "latency-policy",
        policy_latency_smallest,
        "research"
    )


def test_measured_improvement_can_pass_and_activate(tmp_path):
    engine = build_engine(tmp_path)
    result = propose(engine)

    assert result["status"] == "proposed"
    assert result["selected_model"] == ALT
    assert result["baseline"] == 0.0
    assert result["train"] == 1.0
    assert result["heldout"] == 1.0

    with pytest.raises(LearningError):
        engine.activate(result["key"], approved_by="")

    activated = engine.activate(
        result["key"], approved_by="founder"
    )

    assert activated["status"] == "activated"
    assert engine.rollback(result["key"])["status"] == "rolled_back"


def test_holdout_regression_rejects_frozen_selection(tmp_path):
    engine = build_engine(
        tmp_path,
        heldout_alt=False,
        heldout_base=True
    )

    result = propose(engine)

    assert result["selected_model"] == ALT
    assert result["heldout"] == 0.0
    assert result["heldout_baseline"] == 1.0
    assert result["no_regression"] is False
    assert result["status"] == "rejected"

    with pytest.raises(LearningError):
        engine.activate(result["key"], approved_by="founder")


def test_no_measured_improvement_is_rejected(tmp_path):
    engine = build_engine(
        tmp_path,
        train_base=True,
        heldout_base=True
    )

    result = propose(engine)

    assert result["beats_baseline"] is False
    assert result["status"] == "rejected"


def test_missing_comparative_evidence_fails_closed(tmp_path):
    engine = build_engine(
        tmp_path,
        omit_heldout_alt=True
    )

    with pytest.raises(
        LearningError, match="comparative measured evidence"
    ):
        propose(engine)

def test_validation_regression_blocks_a_candidate_that_passes_heldout(tmp_path):
    clock = itertools.count(1000)
    store = TraceStore(tmp_path, clock=lambda: float(next(clock)))
    for phase, count, baseline_ok, alternate_ok in (
        ("heldout", 20, False, True),
        ("validation", 12, True, False),
        ("train", 48, False, True),
    ):
        for index in range(count):
            model = BASE if index % 2 == 0 else ALT
            store.capture(
                "research", model, f"{phase}-{index}", 300 if model == BASE else 100,
                success=baseline_ok if model == BASE else alternate_ok,
            )

    result = propose(LearningEngine(store))

    assert result["train"] == 1.0
    assert result["validation"] == 0.0
    assert result["heldout"] == 1.0
    assert result["status"] == "rejected"

def test_pre_validation_candidate_with_binding_must_be_reproposed(tmp_path):
    engine = build_engine(tmp_path)
    proposal = propose(engine)
    with engine.store._db() as db:
        db.execute("DELETE FROM candidate_validation WHERE key=?", (proposal["key"],))

    with pytest.raises(LearningError, match="validation evidence"):
        engine.activate(proposal["key"], approved_by="founder")
    assert engine.store.active_bindings() == []
