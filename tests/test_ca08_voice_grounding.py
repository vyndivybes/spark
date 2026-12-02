
import ast
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path("backend").resolve()))

import spark_cli_execution as adapter

def test_inventory_names(monkeypatch):
    monkeypatch.setattr(adapter.shutil, "which", lambda _: "fake.exe")
    monkeypatch.setattr(
        adapter.subprocess, "run",
        lambda *a, **k: SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "models": [
                    {"name": "spark-fast:16k"},
                    {"name": "spark-qwen:16k"}
                ]
            })
        )
    )
    result = adapter.execute("models")
    assert result["ok"]
    assert "spark-fast:16k" in result["text"]
    assert "spark-qwen:16k" in result["text"]

def test_local_cli_priority():
    tree = ast.parse(
        Path("backend/spark.py").read_text(encoding="utf-8-sig")
    )
    node = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.AsyncFunctionDef)
        and n.name == "maybe_dispatch_graphify"
    )

    namespace = {"asyncio": asyncio}
    exec(
        compile(ast.Module(body=[node], type_ignores=[]),
                "<voice-test>", "exec"),
        namespace
    )

    calls = []

    async def callback(name, args, utterance):
        calls.append(name)
        return {"ok": True, "text": "Verified inventory."}

    async def send(**kwargs):
        pass

    obj = SimpleNamespace(
        _graphify_dispatched=False,
        _graphify_tool_used=True,
        _user_utterance="Spark what local models are available?",
        on_graphify_query=None,
        on_graphiti_query=None,
        on_obsidian_search=None,
        on_executive_briefing=None,
        on_workspace_action=callback
    )

    asyncio.run(namespace["maybe_dispatch_graphify"](
        obj, SimpleNamespace(send_client_content=send)
    ))

    assert calls == ["local_cli_voice"]
    assert obj._graphify_dispatched
