
import ast
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path("backend").resolve()))

from spark_cli_execution import recognize

def test_speech_recognition_alias():
    assert recognize("Spark check Olaama status") == "status"

def test_typed_local_command(monkeypatch):
    tree = ast.parse(
        Path("backend/server.py").read_text(encoding="utf-8-sig")
    )

    node = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.AsyncFunctionDef)
        and n.name == "user_input"
    )

    node.decorator_list = []

    calls = []
    messages = []

    async def callback(sid, name, arguments, utterance):
        calls.append(name)
        return {"ok": True, "text": "Verified local inventory."}

    async def emit(event, payload, **kwargs):
        messages.append(payload)

    async def handle_text(text):
        calls.append("provider_fallback")

    monkeypatch.setitem(
        sys.modules, "spark_tool_trace",
        SimpleNamespace(record=lambda *a, **k: None)
    )

    monkeypatch.setitem(
        sys.modules, "spark_learning_intelligence",
        SimpleNamespace(
            recognize=lambda _: False,
            learning_report=lambda: ""
        )
    )

    monkeypatch.setitem(
        sys.modules, "spark_adaptive_voice",
        SimpleNamespace(recognize=lambda _: False)
    )

    ns = {
        "asyncio": asyncio,
        "SETTINGS": {},
        "audio_loop": SimpleNamespace(
            owner_sid="authorized",
            session=object(),
            provider="groq",
            handle_text=handle_text
        ),
        "sio": SimpleNamespace(
            emit=emit,
            manager=SimpleNamespace(
                is_connected=lambda *a: True
            )
        ),
        "voice_workspace_action": callback
    }

    exec(
        compile(
            ast.Module(body=[node], type_ignores=[]),
            "<typed-grounding>", "exec"
        ),
        ns
    )

    async def exercise():
        await ns["user_input"](
            "authorized",
            {"text": "Spark list local models"}
        )
        await asyncio.sleep(0)

    asyncio.run(exercise())

    assert calls == ["local_cli_voice"]
    assert messages == [{
        "sender": "Spark",
        "text": "Verified local inventory."
    }]

    calls.clear()
    messages.clear()

    asyncio.run(ns["user_input"](
        "unauthorized",
        {"text": "Spark list local models"}
    ))

    assert not calls
    assert not messages
