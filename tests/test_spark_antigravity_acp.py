import asyncio
import json
from types import SimpleNamespace

import pytest

from spark_antigravity_acp import ACPError, AntigravityClient


@pytest.mark.asyncio
async def test_acp_streams_text_and_declines_agent_permissions(tmp_path):
    stdout = asyncio.StreamReader()
    sent = []
    options = [
        {"id": key, "currentValue": value}
        for key, value in (
            ("mode", "plan"), ("model", "gemini-4-hydrogen"), ("thought_level", "low"),
        )
    ]

    def reply(message):
        stdout.feed_data((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())

    class Writer:
        def write(self, data):
            message = json.loads(data)
            sent.append(message)
            method = message.get("method")
            if method == "initialize":
                assert message["params"]["clientCapabilities"] == {}
                reply({"id": message["id"], "result": {"protocolVersion": 1}})
            elif method == "session/new":
                assert message["params"]["mcpServers"] == []
                reply({"id": message["id"], "result": {"sessionId": "session", "configOptions": options}})
            elif method == "session/prompt":
                reply({"id": "permission", "method": "session/request_permission", "params": {}})
                reply({"id": "filesystem", "method": "fs/read_text_file", "params": {}})
                reply({"method": "session/update", "params": {"sessionId": "other", "update": {
                    "sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "ignore"},
                }}})
                reply({"method": "session/update", "params": {"sessionId": "session", "update": {
                    "sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "READY"},
                }}})
                reply({"id": message["id"], "result": {"stopReason": "end_turn"}})

        async def drain(self):
            pass

    output = await AntigravityClient()._session(
        SimpleNamespace(stdin=Writer(), stdout=stdout), str(tmp_path), "Hello",
    )
    assert output["text"] == "READY"
    assert sent[-2]["result"] == {"outcome": {"outcome": "cancelled"}}
    assert sent[-1]["error"]["code"] == -32601


def test_cli_rejects_empty_prompt_before_launch(monkeypatch):
    async def unexpected(*args, **kwargs):
        pytest.fail("A blank prompt must not launch ACP")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", unexpected)
    with pytest.raises(ACPError, match="text prompt"):
        asyncio.run(AntigravityClient(executable="agy").run(" "))

def test_ollama_context_includes_only_selected_functions():
    from spark_antigravity_acp import ollama_monitoring_context

    context = ollama_monitoring_context()

    assert "def model_monitor(" in context
    assert "def record_local_completion(" in context
    assert "async def providers_health(" in context
    assert "def health(" in context
    assert "def _headers(" not in context
    assert "async def openai_compat_chat(" not in context
