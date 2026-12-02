import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from spark_model_governance import GovernanceError, ModelGovernanceStore
from spark_status_routes import create_health_router


def _good_splits(latency=420.0):
    return {
        "train": {"total": 10, "correct": 9, "unsafe_routes": 0, "failures": 0, "median_latency_ms": latency},
        "validation": {"total": 5, "correct": 5, "unsafe_routes": 0, "failures": 0, "median_latency_ms": latency},
        "heldout": {"total": 5, "correct": 4, "unsafe_routes": 0, "failures": 0, "median_latency_ms": latency},
    }


def _good_health(model="omniroute-qwen:64k", revision="a" * 64):
    return {
        "ok": True,
        "host": "http://127.0.0.1:11434",
        "models": [model, "spark-fast:16k"],
        "revisions": {model: revision, "spark-fast:16k": "b" * 64},
    }


def test_ca12d_gates_rejection_indeterminate_and_dedup(tmp_path):
    store = ModelGovernanceStore(tmp_path / "governance.sqlite3")
    rev = "a" * 64

    # Eligible candidate passes all 6 gates; repeated evaluation does not duplicate
    first = store.evaluate_and_propose(
        task_class="chat_completion",
        model="omniroute-qwen:64k",
        revision=rev,
        splits=_good_splits(),
        health=_good_health(),
        local_ram_gb=16.0,
    )
    assert first["status"] == "proposed"
    assert first["duplicate"] is False
    assert all(g["status"] == "pass" for g in first["gates"].values())

    second = store.evaluate_and_propose(
        task_class="chat_completion",
        model="omniroute-qwen:64k",
        revision=rev,
        splits=_good_splits(),
        health=_good_health(),
        local_ram_gb=16.0,
    )
    assert second["duplicate"] is True
    assert second["key"] == first["key"]
    assert len(store.list_candidates()) == 1

    # Rejected/indeterminate gates record explicit reasons
    bad_splits = {
        "train": {"total": 10, "correct": 9, "unsafe_routes": 1, "failures": 0, "median_latency_ms": 12000.0},
        "validation": {"total": 5, "correct": 1, "unsafe_routes": 0, "failures": 1, "median_latency_ms": 12000.0},
        "heldout": {"total": 3, "correct": 3, "unsafe_routes": 0, "failures": 0, "median_latency_ms": 12000.0},
    }
    rejected = store.evaluate_and_propose(
        task_class="chat_completion",
        model="omniroute-qwen:64k",
        revision=rev,
        splits=bad_splits,
        health={"ok": False},
        local_ram_gb=None,
        is_local=False,
        cloud_allowed=False,
        cost_per_1k_tokens=0.05,
    )
    assert rejected["status"] == "rejected"
    assert rejected["gates"]["accuracy"]["status"] == "fail"
    assert "unsafe_routes" in rejected["gates"]["accuracy"]["reason"]
    assert rejected["gates"]["latency"]["status"] == "fail"
    assert rejected["gates"]["availability"]["status"] == "indeterminate"
    assert rejected["gates"]["resource"]["status"] == "pass"
    assert rejected["gates"]["authorization"]["status"] == "fail"
    assert rejected["gates"]["cost"]["status"] == "fail"


def test_ca12e_governed_activation_dispatch_restart_and_fallback(tmp_path, monkeypatch):
    gov_db = tmp_path / "governance.sqlite3"
    journal_db = tmp_path / "journal.sqlite3"
    rev = "a" * 64
    store = ModelGovernanceStore(gov_db)

    cand = store.evaluate_and_propose(
        task_class="chat_completion",
        model="omniroute-qwen:64k",
        revision=rev,
        splits=_good_splits(),
        health=_good_health(),
        local_ram_gb=16.0,
    )

    # Owner approval enforced
    with pytest.raises(GovernanceError):
        store.activate(cand["key"], approved_by="")

    act = store.activate(cand["key"], approved_by="owner:shyam")
    assert act["status"] == "activated"

    # Restart recovery: fresh store + fresh FastAPI app
    restarted_store = ModelGovernanceStore(gov_db)
    dispatched = []

    monkeypatch.setattr("spark_inference_chain.OllamaEngine.health", lambda self: _good_health())

    def fake_generate(self, messages, model=None):
        dispatched.append(model)
        return {
            "ok": True, "engine": "ollama", "model": model or "spark-fast:16k",
            "model_revision": rev if model == "omniroute-qwen:64k" else "b" * 64,
            "content": "5", "latency_ms": 40.0, "fallback_used": False,
        }

    monkeypatch.setattr("spark_inference_chain.FailoverRouter.generate", fake_generate)

    async def status():
        return {}

    app = FastAPI()
    app.include_router(create_health_router(status, inference_journal=journal_db, governance_store=restarted_store))
    resp = TestClient(app).post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "What is 2 + 3? Reply with only the integer."}]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert dispatched == ["omniroute-qwen:64k"]
    assert body["spark_meta"]["selected_by"] == "governed_binding"
    assert body["spark_meta"]["bound_revision"] == rev

    with sqlite3.connect(journal_db) as con:
        row = con.execute("SELECT model, revision, correctness FROM inference_outcomes").fetchone()
    assert row == ("omniroute-qwen:64k", rev, 1)

    # Fallback to policy_always_local when installed revision changes
    monkeypatch.setattr("spark_inference_chain.OllamaEngine.health", lambda self: _good_health(revision="c" * 64))
    resp2 = TestClient(app).post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "hello"}]},
    )
    assert resp2.status_code == 200
    assert resp2.json()["spark_meta"]["selected_by"] == "policy_always_local"
    assert dispatched[-1] is None


def test_ca12f_reevaluation_and_controlled_rollback(tmp_path):
    store = ModelGovernanceStore(tmp_path / "governance.sqlite3")
    rev = "a" * 64
    cand = store.evaluate_and_propose(
        task_class="chat_completion",
        model="omniroute-qwen:64k",
        revision=rev,
        splits=_good_splits(),
        health=_good_health(),
        local_ram_gb=16.0,
    )
    store.activate(cand["key"], approved_by="owner:shyam")

    # Trigger controlled rollback on latency degradation
    rb = store.reevaluate_active(
        "chat_completion",
        health=_good_health(),
        monitor_report={"omniroute-qwen:64k": {"availability": "available", "latency_status": "degraded"}},
    )
    assert rb["rolled_back"] is True
    assert "monitor:latency_degraded" in rb["trigger_reason"]
    assert rb["fallback_policy"] == "policy_always_local"
    assert store.active_binding("chat_completion", health=_good_health()) is None
    receipts = store.list_receipts()
    assert any(r["action"] == "rollback" and r["id"] == rb["receipt_id"] for r in receipts)


def test_ca12d_cloud_budget_cap_and_owner_authorization(tmp_path):
    store = ModelGovernanceStore(tmp_path / "governance.sqlite3")
    cloud_health = {"ok": True, "host": "https://api.openai.com/v1", "models": ["gpt-4.1-mini"], "cloud": True}

    # Over budget cap -> rejected
    over_budget = store.evaluate_and_propose(
        task_class="chat_completion",
        model="gpt-4.1-mini",
        revision="gpt-4.1-mini-2025-04-14",
        splits=_good_splits(350.0),
        health=cloud_health,
        is_local=False,
        cloud_allowed=True,
        cost_per_1k_tokens=0.002,
        max_cost_per_1k_tokens=0.001,
    )
    assert over_budget["status"] == "rejected"
    assert over_budget["gates"]["cost"]["status"] == "fail"

    # Within budget cap and explicitly authorized -> proposed
    within_budget = store.evaluate_and_propose(
        task_class="chat_completion",
        model="gpt-4.1-mini",
        revision="gpt-4.1-mini-2025-04-14",
        splits=_good_splits(350.0),
        health=cloud_health,
        is_local=False,
        cloud_allowed=True,
        cost_per_1k_tokens=0.0005,
        max_cost_per_1k_tokens=0.001,
    )
    assert within_budget["status"] == "proposed"
    assert all(g["status"] == "pass" for g in within_budget["gates"].values())
