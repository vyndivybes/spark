"""Approved routing must match the evaluated model, across restarts."""
import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from spark_trace_learning import (
    TraceStore, LearningEngine, LearningError, AdaptiveRouter,
    policy_latency_smallest,
)

BASE = "ollama-local"
ALT = "llamacpp-local"


def seed(store, task="research", alt=ALT):
    for i in range(80):
        model = BASE if i % 2 == 0 else alt
        store.capture(task, model, f"synthetic-{i}",
                      300 if model == BASE else 100,
                      success=model != BASE)


def fixture_store(root):
    ticks = itertools.count(1000)
    return TraceStore(root, clock=lambda: float(next(ticks)))


def test_frozen_binding_survives_new_evidence_and_restart(tmp_path):
    store = fixture_store(tmp_path)
    seed(store)
    engine = LearningEngine(store)
    p = engine.propose("custom-name", policy_latency_smallest, "research")
    assert p["status"] == "proposed"
    assert AdaptiveRouter(store).select("research")["model"] == BASE
    engine.activate(p["key"], approved_by="founder")
    for i in range(80):
        store.capture("research", BASE, f"drift-{i}", 1, success=True)
    router = AdaptiveRouter(TraceStore(tmp_path))
    assert router.select("research")["model"] == ALT
    assert router.select("research")["candidate_key"] == p["key"]
    assert router.select("coding")["model"] == BASE
    assert router.select("research", apply_policy=False)["model"] == BASE
    LearningEngine(TraceStore(tmp_path)).rollback(p["key"])
    assert router.select("research")["model"] == BASE
    assert AdaptiveRouter(TraceStore(tmp_path)).select("research")["model"] == BASE


def test_task_bindings_and_conflicting_activation(tmp_path):
    store = fixture_store(tmp_path)
    seed(store, "research")
    seed(store, "coding")
    engine = LearningEngine(store)
    a = engine.propose("first", policy_latency_smallest, "research")
    b = engine.propose("second", policy_latency_smallest, "research")
    c = engine.propose("coding-policy", policy_latency_smallest, "coding")
    engine.activate(a["key"], approved_by="founder")
    engine.activate(c["key"], approved_by="founder")
    with pytest.raises(LearningError, match="Rollback"):
        engine.activate(b["key"], approved_by="founder")
    engine.rollback(a["key"])
    router = AdaptiveRouter(store)
    assert router.select("research")["model"] == BASE
    assert router.select("coding")["model"] == ALT


def test_legacy_candidate_requires_fresh_evaluation(tmp_path):
    store = fixture_store(tmp_path)
    with store._db() as db:
        db.execute("INSERT INTO candidates VALUES(?,?,?,?,?,?,?,?)",
                   ("c-legacy", "latency-smallest", 1., 1., 0.,
                    "proposed", None, 1000.))
    engine = LearningEngine(store)
    with pytest.raises(LearningError, match="binding"):
        engine.activate("c-legacy", approved_by="founder")
    assert AdaptiveRouter(store).select("research")["model"] == BASE


def test_approved_model_respects_resource_and_permission_guards(tmp_path):
    store = fixture_store(tmp_path)
    seed(store, "research")
    seed(store, "coding", "groq-free-cloud")
    engine = LearningEngine(store)
    p = engine.propose("local-model", policy_latency_smallest, "research")
    q = engine.propose("cloud-model", policy_latency_smallest, "coding")
    engine.activate(p["key"], approved_by="founder")
    engine.activate(q["key"], approved_by="founder")
    router = AdaptiveRouter(store, cloud_allowed=False, local_ram_gb=4)
    with pytest.raises(LearningError, match="resource"):
        router.select("research")
    with pytest.raises(LearningError, match="resource"):
        router.select("coding")
    route = AdaptiveRouter(store, cloud_allowed=False).select("coding")
    assert route["model"] == BASE
    assert route["approved_policy_applied"] is False


def test_workbench_dispatch_restart_and_rollback(tmp_path):
    import asyncio
    from spark_workspace import SparkWorkspace
    from spark_workbench import Workbench

    async def exercise():
        wb = Workbench(SparkWorkspace(str(tmp_path)))
        try:
            clock = itertools.count(1000)
            wb.learning_store.clock = lambda: float(next(clock))
            seed(wb.learning_store)
            p = await wb.execute("learning_propose", "general", {
                "name": "custom-research", "policy": "latency-smallest",
                "task_class": "research"
            })
            assert p["status"] == "proposed"
            await wb.execute("learning_activate", "general", {
                "key": p["key"], "approved_by": "founder"
            })
            result = await wb.execute("router_select", "general", {
                "task_class": "research", "apply_policy": True
            })
            assert result["model"] == ALT
        finally:
            await wb.integrations.close()
            await wb.intelligence.close()

        wb = Workbench(SparkWorkspace(str(tmp_path)))
        try:
            result = await wb.execute("router_select", "general", {
                "task_class": "research", "apply_policy": True
            })
            assert result["model"] == ALT
            status = await wb.execute("learning_status", "general", {})
            assert status["active_bindings"][0]["key"] == p["key"]
            await wb.execute("learning_rollback", "general", {"key": p["key"]})
            result = await wb.execute("router_select", "general", {
                "task_class": "research", "apply_policy": True
            })
            assert result["model"] == BASE
        finally:
            await wb.integrations.close()
            await wb.intelligence.close()

    asyncio.run(exercise())
