
import sys
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

import spark_bounded_router as router
from spark_cli_execution import recognize, execute

def forbidden_inference(*args):
    raise AssertionError("Unnecessary inference")

def test_fast_path_recognition():
    assert recognize(
        "Spark check the local Ollama server."
    ) == "approved:check the local ollama server"

def test_direct_cli(monkeypatch):
    monkeypatch.setattr(
        router, "select_route", forbidden_inference
    )

    for text, expected in [
        ("check the local ollama server", "status"),
        ("show available local ai models", "models")
    ]:
        result = router.execute_approved(
            text,
            lambda action: {
                "ok": action == expected,
                "text": action
            }
        )

        assert result == {"ok": True, "text": expected}

def test_direct_chrome(monkeypatch):
    monkeypatch.setattr(
        router, "select_route", forbidden_inference
    )

    async def pages():
        return {"ok": True, "text": "Verified Chrome page"}

    monkeypatch.setattr(router, "chrome_pages", pages)

    assert execute(
        recognize("List isolated Chrome tabs.")
    ) == {"ok": True, "text": "Verified Chrome page"}

def test_unapproved_route():
    assert not router.execute_approved(
        "delete all models",
        forbidden_inference
    )["ok"]

def test_timeout_is_explicit(monkeypatch):
    async def pages():
        raise TimeoutError()

    monkeypatch.setattr(router, "chrome_pages", pages)

    result = router.execute_approved(
        "list isolated chrome tabs",
        forbidden_inference
    )

    assert result["ok"] is False
    assert "timed out" in result["error"]
