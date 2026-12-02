
import asyncio
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

from spark_cli_execution import recognize, execute

def test_hermes_voice_aliases():
    assert recognize("Run Hermes health check.") == "hermes:start"
    assert recognize("Hermes execution status.") == "hermes:status"
    assert recognize("Cancel Hermes execution.") == "hermes:cancel"

def test_direct_execution_denied():
    assert execute("hermes:start")["ok"] is False

def test_receipt_order_and_integrity():
    from spark_hermes_autonomy import verify

    baseline = {
        "ollama_health": {"ok": True, "text": "Healthy."},
        "ollama_models": {"ok": True, "text": "Five models."}
    }

    rows = [
        {"tool": name, "result": value, "injected": False}
        for name, value in baseline.items()
    ]

    assert verify(rows, baseline)
    assert not verify(rows[::-1], baseline)
    assert not verify([], baseline)

    rows[0]["result"] = {"ok": True, "text": "False evidence."}
    assert not verify(rows, baseline)

def test_unapproved_adapter_operation():
    from spark_hermes_autonomy import dispatch

    def forbidden(action):
        raise AssertionError("Unauthorized execution")

    assert not dispatch("shell", {}, forbidden)["ok"]
    assert not dispatch(
        "ollama_health", {"command": "anything"}, forbidden
    )["ok"]

def test_owner_isolation_and_cancellation():
    from spark_hermes_autonomy import Jobs

    def runner(cancel):
        cancel.wait(3)
        return {"ok": False, "error": "Cancelled."}

    async def run():
        jobs = Jobs(runner)
        session = object()

        result = await jobs.command(
            "owner", session, "start", lambda: True
        )

        assert result["ok"]

        assert not (await jobs.command(
            "other", session, "status", lambda: True
        ))["ok"]

        assert not (await jobs.command(
            "owner", object(), "status", lambda: True
        ))["ok"]

        assert (await jobs.command(
            "owner", session, "cancel", lambda: True
        ))["ok"]

        await asyncio.wait_for(jobs.task, 5)

        assert not (await jobs.command(
            "owner", session, "status", lambda: True
        ))["ok"]

    asyncio.run(run())

def test_authorization_revocation():
    from spark_hermes_autonomy import Jobs

    allowed = [True]

    def runner(cancel):
        cancel.wait(3)
        return {"ok": True, "text": "Must not be disclosed."}

    async def run():
        jobs = Jobs(runner)
        session = object()

        assert (await jobs.command(
            "owner", session, "start", lambda: allowed[0]
        ))["ok"]

        allowed[0] = False

        await asyncio.wait_for(jobs.task, 5)

        assert not (await jobs.command(
            "owner", session, "status", lambda: False
        ))["ok"]

        assert jobs.result.get("ok") is False

    asyncio.run(run())
