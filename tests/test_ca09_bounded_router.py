
import sys
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

import spark_bounded_router as router

def test_approved_scope():
    assert router.candidate("list isolated chrome tabs")
    assert not router.candidate("list my personal chrome tabs")
    assert not router.candidate("delete all models")
    assert not router.candidate("run arbitrary powershell")

def test_route_mismatch_denied(monkeypatch):
    monkeypatch.setattr(
        router, "select_route",
        lambda _: {"route": "ollama_status"}
    )

    result = router.execute_guided(
        "list isolated chrome tabs",
        lambda _: {"ok": True}
    )

    assert result["ok"] is False

def test_unapproved_request_denied():
    result = router.execute_guided(
        "delete all models",
        lambda _: {"ok": True}
    )

    assert result["ok"] is False

def test_verified_cli_execution(monkeypatch):
    monkeypatch.setattr(
        router, "select_route",
        lambda _: {"route": "list_local_models"}
    )

    result = router.execute_guided(
        "show available local ai models",
        lambda action: {
            "ok": action == "models",
            "text": "Verified inventory"
        }
    )

    assert result == {
        "ok": True,
        "text": "Verified inventory"
    }

def test_adapter_integration():
    from spark_cli_execution import recognize

    assert recognize("Spark list isolated Chrome tabs")
    assert recognize("Spark check Ollama status") == "status"
    assert recognize("Delete all models") is None
