
import ast
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path("backend").resolve()))

def packet(user="", model="", audio=None):
    return NS(
        data=audio,
        tool_call=None,
        server_content=NS(
            grounding_metadata=None,
            turn_complete=True,
            input_transcription=NS(text=user) if user else None,
            output_transcription=NS(text=model) if model else None
        )
    )

def exercise(turns):
    source = Path("backend/spark.py").read_text(
        encoding="utf-8-sig"
    )

    node = next(
        n for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.AsyncFunctionDef)
        and n.name == "receive_audio"
    )

    namespace = {"asyncio": asyncio}

    exec(
        compile(
            ast.Module(body=[node], type_ignores=[]),
            "<response-test>", "exec"
        ),
        namespace
    )

    audio = []
    messages = []
    calls = []
    pending = iter(turns)

    def receive():
        try:
            item = next(pending)
        except StopIteration:
            raise asyncio.CancelledError()

        async def stream():
            yield item

        return stream()

    async def send_client_content(**kwargs):
        pass

    async def execute(name, args, text):
        calls.append(name)
        return {"ok": True, "text": "Ollama is running."}

    core = NS(
        session=NS(
            receive=receive,
            send_client_content=send_client_content
        ),
        browser_audio=True,
        on_browser_audio=audio.append,
        on_audio_data=None,
        on_transcription=messages.append,
        on_web_sources=None,
        on_workspace_action=execute,
        on_graphify_query=None,
        on_graphiti_query=None,
        on_obsidian_search=None,
        on_executive_briefing=None,
        _grounding_signature=None,
        _graphify_dispatched=False,
        _user_utterance="",
        _last_input_transcription="",
        _last_output_transcription="",
        chat_buffer={"sender": "", "text": ""},
        project_manager=NS(log_chat=lambda *a: None),
        clear_audio_queue=lambda: None
    )

    def flush():
        core.chat_buffer = {"sender": "", "text": ""}

    core.flush_chat = flush

    async def run():
        try:
            await namespace["receive_audio"](core)
        except asyncio.CancelledError:
            pass

    asyncio.run(run())

    answers = [
        m["text"] for m in messages
        if m["sender"].lower() == "spark"
    ]

    return audio, answers, calls

def test_local_response_ownership():
    audio, answers, calls = exercise([
        packet(
            user="Check the local Ollama server.",
            model="I cannot verify that.",
            audio=b"incorrect"
        ),
        packet(
            model="Ollama is running.",
            audio=b"verified"
        )
    ])

    assert answers == ["Ollama is running."]
    assert audio == [b"verified"]
    assert calls == ["local_cli_voice"]

def test_unverified_narration_suppressed():
    audio, answers, calls = exercise([
        packet(
            user="Check the local Ollama server.",
            model="Unavailable.",
            audio=b"incorrect"
        ),
        packet(
            model="Ollama is not running.",
            audio=b"wrong"
        )
    ])

    assert answers == ["Ollama is running."]
    assert audio == []
    assert calls == ["local_cli_voice"]

def test_normal_conversation_preserved():
    audio, answers, calls = exercise([
        packet(
            user="Hello Spark.",
            model="Hello there.",
            audio=b"normal"
        )
    ])

    assert answers == ["Hello there."]
    assert audio == [b"normal"]
    assert calls == []


def test_interrupted_presenter_command():
    audio, answers, calls = exercise([
        packet(
            user="Check the local Ollama server.",
            model="Unavailable.",
            audio=b"incorrect"
        ),
        packet(
            user="Stop scrolling.",
            model="Ollama is running.",
            audio=b"obsolete"
        ),
        packet(
            model="Ollama is running.",
            audio=b"verified"
        )
    ])

    assert calls == [
        "local_cli_voice",
        "local_cli_voice"
    ]

    assert answers == [
        "Ollama is running.",
        "Ollama is running."
    ]

    assert audio == [b"verified"]
