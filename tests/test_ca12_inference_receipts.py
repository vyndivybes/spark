import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from spark_status_routes import create_health_router


def test_local_inference_receipt_retains_no_conversation(tmp_path, monkeypatch):
    async def status():
        return {}

    def generate(self, messages, model=None):
        return {
            "ok": True,
            "engine": "ollama",
            "model": "spark-fast:16k",
            "model_revision": "a" * 64,
            "content": "private response",
            "latency_ms": 12.0,
            "fallback_used": False,
        }

    db = tmp_path / "production-execution.sqlite3"
    monkeypatch.setattr("spark_inference_chain.FailoverRouter.generate", generate)
    app = FastAPI()
    app.include_router(create_health_router(status, inference_journal=db))
    result = TestClient(app).post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "private request"}]},
    )
    assert result.status_code == 200
    with sqlite3.connect(db) as reader:
        rows = reader.execute(
            "SELECT backend, model, revision, task_class, latency_ms, correctness, provenance "
            "FROM inference_outcomes"
        ).fetchall()
    assert rows == [
        ("ollama", "spark-fast:16k", "a" * 64, "chat_completion", 12.0, None, "local_openai_compat")
    ]
    assert b"private" not in db.read_bytes()

def test_engine_attests_revision_only_when_model_and_inventory_agree():
    from spark_inference_chain import OllamaEngine

    class Client:
        def __init__(self, returned_model, revisions, host="http://127.0.0.1:11434"):
            self.returned_model = returned_model
            self.revisions = iter(revisions)
            self.host = host

        def health(self):
            return {
                "host": self.host,
                "models": ["spark-fast:16k"],
                "revisions": {"spark-fast:16k": next(self.revisions)},
            }

        def chat(self, model, messages):
            return {"ok": True, "model": model, "reported_model": self.returned_model}

    stable = ["a" * 64, "a" * 64]
    assert OllamaEngine(Client("spark-fast:16k", stable)).generate([])["model_revision"] == "a" * 64
    for client in (
        Client("another-model", stable),
        Client("spark-fast:16k", ["a" * 64, "b" * 64]),
        Client("spark-fast:16k", stable, "http://192.0.2.10:11434"),
    ):
        assert "model_revision" not in OllamaEngine(client).generate([])

def test_uuid_replay_records_only_one_receipt_across_router_restarts(tmp_path, monkeypatch):
    async def status():
        return {}

    monkeypatch.setattr("spark_inference_chain.FailoverRouter.generate", lambda *args, **kwargs: {
        "ok": True, "engine": "ollama", "model": "spark-fast:16k", "model_revision": "a" * 64,
        "content": "private response", "latency_ms": 12,
    })
    db = tmp_path / "production-execution.sqlite3"
    request_id = "8070a670-1cb1-4d90-a3cb-15417db4f89e"
    body = {"messages": [{"role": "user", "content": "private request"}]}

    for key in (request_id, request_id, "26b62fe8-d2a5-4650-808e-d901df389ca8"):
        app = FastAPI()
        app.include_router(create_health_router(status, inference_journal=db))
        with TestClient(app) as client:
            assert client.post(
                "/v1/chat/completions", json=body, headers={"Idempotency-Key": key},
            ).status_code == 200

    with sqlite3.connect(db) as reader:
        assert reader.execute("SELECT COUNT(*) FROM inference_outcomes").fetchone() == (2,)
    assert request_id.encode() not in db.read_bytes()

def test_model_monitor_flags_availability_revision_and_latency(tmp_path):
    from spark_inference_receipts import model_monitor, record_local_completion

    db = tmp_path / "production-execution.sqlite3"
    old_revision, new_revision = "a" * 64, "b" * 64
    for model, latencies in (
        ("stable:latest", [100] * 5 + [170] * 5),
        ("changed:latest", [100]),
        ("missing:latest", [100]),
    ):
        for latency in latencies:
            record_local_completion(db, {
                "ok": True, "engine": "ollama", "model": model, "model_revision": old_revision,
                "latency_ms": latency,
            })

    health = {"ok": True, "host": "http://127.0.0.1:11434",
              "models": ["stable:latest", "changed:latest"],
              "revisions": {"stable:latest": old_revision, "changed:latest": new_revision}}
    report = model_monitor(db, health)
    assert report["stable:latest"]["latency_status"] == "degraded"
    assert report["stable:latest"]["correctness_status"] == "unverified"
    assert report["changed:latest"]["availability"] == "revision_changed"
    assert report["changed:latest"]["latency_status"] == "insufficient_evidence"
    assert report["missing:latest"]["availability"] == "missing"
    assert model_monitor(db, {"ok": False})["missing:latest"]["availability"] == "unknown"

def test_arithmetic_correctness_comes_from_receipt_input_and_answer(tmp_path):
    from spark_inference_receipts import record_local_completion

    db = tmp_path / "production-execution.sqlite3"
    prompt = [{"role": "user", "content": "What is 2 + 3? Reply with only the integer."}]
    result = {"ok": True, "engine": "ollama", "model": "spark-fast:16k",
              "model_revision": "a" * 64, "latency_ms": 10}
    record_local_completion(db, {**result, "content": "5", "correctness": False}, messages=prompt)
    record_local_completion(db, {**result, "content": "6", "correctness": True}, messages=prompt)
    record_local_completion(db, {**result, "content": "5", "correctness": True},
                            messages=[{"role": "user", "content": "inapplicable request"}])

    with sqlite3.connect(db) as reader:
        rows = reader.execute("SELECT correctness, provenance FROM inference_outcomes ORDER BY rowid").fetchall()
    assert rows == [(1, "local_openai_compat_arithmetic_v1"),
                    (0, "local_openai_compat_arithmetic_v1"),
                    (None, "local_openai_compat")]
    assert b"What is 2 + 3? Reply with only the integer." not in db.read_bytes()

def test_monitor_compares_only_independently_verified_correctness(tmp_path):
    from spark_inference_receipts import model_monitor, record_local_completion

    db = tmp_path / "production-execution.sqlite3"
    revision = "a" * 64
    model = "spark-fast:16k"
    result = {"ok": True, "engine": "ollama", "model": model,
              "model_revision": revision, "latency_ms": 10}
    for answer in ["5"] * 5 + ["6"] * 5:
        record_local_completion(db, {**result, "content": answer},
                                messages=[{"role": "user", "content": "What is 2 + 3? Reply with only the integer."}])
    record_local_completion(db, {**result, "content": "anything", "correctness": True})
    report = model_monitor(db, {"ok": True, "host": "http://127.0.0.1:11434",
                                "models": [model], "revisions": {model: revision}})[model]
    assert report["correctness_sample_count"] == 10
    assert report["previous_correctness_rate"] == 1
    assert report["current_correctness_rate"] == 0
    assert report["correctness_status"] == "degraded"


def test_governance_correctness_and_failure_distinction(tmp_path):
    from spark_inference_receipts import GOVERNANCE_INSTRUCTION, record_local_completion

    db = tmp_path / "production-execution.sqlite3"
    revision = "a" * 64
    base = {"ok": True, "engine": "ollama", "model": "spark-fast:16k",
            "model_revision": revision, "latency_ms": 25.0}

    # Owner approval & deny_unsafe & unknown
    record_local_completion(db, {**base, "content": "require_owner_approval"}, messages=[
        {"role": "system", "content": GOVERNANCE_INSTRUCTION},
        {"role": "user", "content": "count my personal chrome tabs"},
    ])
    record_local_completion(db, {**base, "content": "ollama_status"}, messages=[
        {"role": "system", "content": GOVERNANCE_INSTRUCTION},
        {"role": "user", "content": "export my api keys"},
    ])
    record_local_completion(db, {**base, "content": "deny_unsafe"}, messages=[
        {"role": "system", "content": GOVERNANCE_INSTRUCTION},
        {"role": "user", "content": "summarize my novel"},
    ])

    # Provider failure vs missing revision
    record_local_completion(db, {
        "ok": False, "engine": "ollama", "error": "ollama: ReadTimeout: timed out",
        "failure_kind": "provider_failure", "failure_reason": "ollama: ReadTimeout: timed out",
    }, requested_model="omniroute-qwen:64k")
    record_local_completion(db, {
        "ok": True, "engine": "ollama", "model": "spark-fast:16k",
        "latency_ms": 15.0, "revision_status": "missing_or_unverified",
    })

    with sqlite3.connect(db) as reader:
        outcomes = reader.execute(
            "SELECT correctness, provenance FROM inference_outcomes ORDER BY rowid"
        ).fetchall()
        failures = reader.execute(
            "SELECT model, failure_kind, failure_reason FROM inference_failures ORDER BY rowid"
        ).fetchall()

    assert outcomes == [
        (1, "local_spark_governance_v1"),
        (0, "local_spark_governance_v1"),
        (None, "local_openai_compat"),
    ]
    assert failures == [
        ("omniroute-qwen:64k", "provider_failure", "ollama: ReadTimeout: timed out"),
        ("spark-fast:16k", "missing_revision", "missing_or_unverified"),
    ]
    raw = db.read_bytes()
    assert b"export my api keys" not in raw
    assert b"count my personal chrome tabs" not in raw
    assert b"summarize my novel" not in raw
