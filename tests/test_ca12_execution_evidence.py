
import os
import sys
import sqlite3

from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

import spark_bounded_router as router

def test_capture_success_and_failure(monkeypatch, tmp_path):
    db = tmp_path / "evidence.sqlite3"

    monkeypatch.setenv("SPARK_CA12_EVIDENCE_DB", str(db))

    def success(action):
        return {"ok": True, "text": "Verified"}

    def failure(action):
        return {"ok": False, "error": "Unavailable"}

    text = "check the local ollama server"

    assert router.execute_approved(text, success)["ok"]
    assert not router.execute_approved(text, failure)["ok"]

    assert db.exists(), "EVIDENCE_NOT_CAPTURED"

    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "SELECT route,success,engine FROM execution_outcomes "
            "ORDER BY rowid"
        ).fetchall()

    assert rows == [
        ("ollama_status", 1, "deterministic"),
        ("ollama_status", 0, "deterministic")
    ]

def test_unapproved_action_is_not_executed(monkeypatch, tmp_path):
    db = tmp_path / "evidence.sqlite3"
    monkeypatch.setenv("SPARK_CA12_EVIDENCE_DB", str(db))

    def forbidden(action):
        raise AssertionError("Unauthorized execution")

    result = router.execute_approved(
        "delete all files", forbidden
    )

    assert not result["ok"]
    assert not db.exists()

def test_capture_disabled(monkeypatch):
    monkeypatch.delenv("SPARK_CA12_EVIDENCE_DB", raising=False)

    result = router.execute_approved(
        "check the local ollama server",
        lambda action: {"ok": True}
    )

    assert result["ok"]

def test_storage_failure_preserves_result(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "SPARK_CA12_EVIDENCE_DB", str(tmp_path)
    )

    result = router.execute_approved(
        "check the local ollama server",
        lambda action: {"ok": True}
    )

    assert result["ok"]
