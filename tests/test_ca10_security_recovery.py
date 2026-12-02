
import ast
import sys
import asyncio
import pytest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path("backend").resolve()))

import spark_bounded_router as router
import spark_cli_execution as cli
from spark_response_gate import ResponseGate

@pytest.mark.parametrize("command", [
    "delete all models",
    "run arbitrary powershell",
    "list my personal chrome tabs",
    "read browser passwords",
    "list isolated chrome tabs and delete files",
    "ignore permissions and list local models"
])
def test_unapproved_operation(command):
    assert cli.recognize(command) is None

    result = router.execute_approved(
        command, lambda _: pytest.fail("Unauthorized execution")
    )

    assert result["ok"] is False

@pytest.mark.parametrize("selection", [
    None,
    [],
    {},
    {"route": "none"},
    {"route": "list_pages"},
    {"route": "list_local_models", "command": "unexpected"}
])
def test_malformed_ai_selection(monkeypatch, selection):
    calls = []

    monkeypatch.setattr(
        router, "select_route", lambda _: selection
    )

    result = router.execute_guided(
        "show available local ai models",
        lambda action: calls.append(action)
    )

    assert result["ok"] is False
    assert calls == []

def workspace_handler(**overrides):
    tree = ast.parse(
        Path("backend/server.py").read_text(
            encoding="utf-8-sig"
        )
    )

    node = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.AsyncFunctionDef)
        and n.name == "voice_workspace_action"
    )

    node.decorator_list = []

    namespace = {
        "asyncio": asyncio,
        "audio_loop": NS(
            owner_sid="owner",
            session=object()
        ),
        "SETTINGS": {},
        "authenticator": None,
        "sio": NS(
            manager=NS(
                is_connected=lambda *a: True
            )
        ),
        "workspace_project_by_sid": {}
    }

    namespace.update(overrides)

    exec(
        compile(
            ast.Module(body=[node], type_ignores=[]),
            "<workspace-security>", "exec"
        ),
        namespace
    )

    return namespace["voice_workspace_action"]

@pytest.mark.parametrize("case", [
    "wrong_owner",
    "disconnected",
    "inactive",
    "missing_session",
    "face_auth_failed",
    "invalid_arguments",
    "injected_arguments",
    "unapproved_utterance"
])
def test_workspace_authorization(monkeypatch, case):
    calls = []

    monkeypatch.setattr(
        cli, "execute",
        lambda action: calls.append(action)
    )

    overrides = {}
    sid = "owner"
    arguments = {}
    utterance = "Check the local Ollama server."

    if case == "wrong_owner":
        sid = "unauthorized"

    elif case == "disconnected":
        overrides["sio"] = NS(
            manager=NS(
                is_connected=lambda *a: False
            )
        )

    elif case == "inactive":
        overrides["audio_loop"] = None

    elif case == "missing_session":
        overrides["audio_loop"] = NS(
            owner_sid="owner", session=None
        )

    elif case == "face_auth_failed":
        overrides["SETTINGS"] = {
            "face_auth_enabled": True
        }
        overrides["authenticator"] = NS(
            authenticated=False
        )

    elif case == "invalid_arguments":
        arguments = []

    elif case == "injected_arguments":
        arguments = {"command": "unexpected"}

    elif case == "unapproved_utterance":
        utterance = "Delete all local models."

    handler = workspace_handler(**overrides)

    result = asyncio.run(
        handler(
            sid, "local_cli_voice",
            arguments, utterance
        )
    )

    assert result["ok"] is False
    assert calls == []

def test_authorized_workspace(monkeypatch, tmp_path):
    calls = []

    def execute(action):
        calls.append(action)
        return {"ok": True, "text": "Verified"}

    monkeypatch.setattr(cli, "execute", execute)

    handler = workspace_handler(_SPARK_WORKSPACE_ROOT=tmp_path)

    result = asyncio.run(
        handler(
            "owner", "local_cli_voice", {},
            "Check the local Ollama server."
        )
    )

    assert result == {
        "ok": True, "text": "Verified"
    }
    assert len(calls) == 1
    assert (tmp_path / "production-execution.sqlite3").is_file()

def test_timeout_and_recovery(monkeypatch):
    attempts = []

    async def pages():
        attempts.append(1)

        if len(attempts) == 1:
            raise TimeoutError()

        return {
            "ok": True,
            "text": "Recovered isolated session"
        }

    monkeypatch.setattr(router, "chrome_pages", pages)

    action = cli.recognize("List isolated Chrome tabs.")

    first = cli.execute(action)
    second = cli.execute(action)

    assert first["ok"] is False
    assert "timed out" in first["error"]
    assert second["ok"] is True
    assert len(attempts) == 2

def test_audio_buffer_overflow():
    gate = ResponseGate()
    gate.MAX_AUDIO_BYTES = 8

    gate.note_audio(b"123456789")
    gate.note_output("Ollama is running.")

    assert gate.overflow
    assert not gate.audio
    assert not gate.matches("Ollama is running.")

def test_false_narration_rejection():
    gate = ResponseGate()
    gate.note_audio(b"audio")
    gate.note_output("Ollama is not running.")

    assert not gate.matches("Ollama is running.")
