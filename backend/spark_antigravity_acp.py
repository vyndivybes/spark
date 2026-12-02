"""Explicit, single-turn SPARK client for the installed Antigravity ACP agent."""

from __future__ import annotations

import argparse
import ast
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class ACPError(RuntimeError):
    """A bounded, user-facing ACP failure."""


class AntigravityClient:
    def __init__(self, executable=None, *, timeout=90):
        self.executable = executable or shutil.which("agy")
        self.timeout = timeout

    async def run(self, prompt=None, *, context=None):
        if not self.executable:
            raise ACPError("Install the Antigravity CLI and sign in with agy first.")
        if prompt is not None and (not isinstance(prompt, str) or not 0 < len(prompt.strip()) <= 8000):
            raise ACPError("Enter a text prompt of 1 to 8,000 characters.")
        with tempfile.TemporaryDirectory(prefix="spark-antigravity-", ignore_cleanup_errors=True) as cwd:
            settings = Path(cwd) / "settings.json"
            settings.write_text(json.dumps({
                "useG1Credits": False,
                "allowNonWorkspaceAccess": False,
                "permissions": {"deny": ["command", "write_file", "read_file"]},
            }), encoding="utf-8")
            try:
                agent = await asyncio.create_subprocess_exec(
                    self.executable, "--settings", str(settings), "acp", "--sandbox",
                    "--disable-telemetry", "--include-default-customizations=false",
                    cwd=cwd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL, limit=262144,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                raise ACPError("Antigravity ACP could not start.") from exc
            try:
                async with asyncio.timeout(self.timeout):
                    return await self._session(agent, cwd, prompt, context=context)
            except TimeoutError as exc:
                raise ACPError("Antigravity ACP timed out.") from exc
            finally:
                agent.stdin.close()
                try:
                    await asyncio.wait_for(agent.wait(), 3)
                except TimeoutError:
                    try:
                        agent.kill()
                    except ProcessLookupError:
                        pass
                    await agent.wait()

    async def _session(self, agent, cwd, prompt, *, context=None):
        request_id = 0
        session_id = None
        chunks = []
        reply_length = 0
        permission_declined = False

        async def send(message):
            try:
                agent.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode("utf-8"))
                await agent.stdin.drain()
            except (BrokenPipeError, ConnectionResetError) as exc:
                raise ACPError("Antigravity ACP closed the connection.") from exc

        async def request(method, params):
            nonlocal request_id, reply_length, permission_declined
            request_id += 1
            await send({"id": request_id, "method": method, "params": params})
            while True:
                try:
                    line = await agent.stdout.readline()
                    message = json.loads(line) if line else None
                except (ValueError, UnicodeError) as exc:
                    raise ACPError("Antigravity ACP sent an invalid message.") from exc
                if not isinstance(message, dict):
                    raise ACPError("Antigravity ACP closed or returned an invalid message.")
                incoming_method = message.get("method")
                if incoming_method and "id" in message:
                    if incoming_method == "session/request_permission":
                        permission_declined = True
                        await send({"id": message["id"], "result": {"outcome": {"outcome": "cancelled"}}})
                    else:
                        await send({"id": message["id"], "error": {
                            "code": -32601, "message": "Client capability unavailable",
                        }})
                elif incoming_method == "session/update" and method == "session/prompt":
                    notice = message.get("params") or {}
                    update = notice.get("update") or {}
                    content = update.get("content") or {}
                    if (notice.get("sessionId") == session_id
                            and update.get("sessionUpdate") == "agent_message_chunk"
                            and content.get("type") == "text" and isinstance(content.get("text"), str)):
                        text = content["text"]
                        reply_length += len(text)
                        if reply_length > 32000:
                            raise ACPError("Antigravity ACP exceeded the response limit.")
                        chunks.append(text)
                elif not incoming_method and message.get("id") == request_id:
                    error = message.get("error")
                    if error:
                        if isinstance(error, dict) and error.get("code") == -32000:
                            raise ACPError("Sign in using the Antigravity CLI, then try SPARK again.")
                        raise ACPError(f"Antigravity ACP rejected {method}.")
                    result = message.get("result")
                    if not isinstance(result, dict):
                        raise ACPError(f"Antigravity ACP returned an invalid {method} response.")
                    return result

        initial = await request("initialize", {
            "protocolVersion": 1, "clientCapabilities": {},
            "clientInfo": {"name": "spark", "version": "1.0"},
        })
        if initial.get("protocolVersion") != 1:
            raise ACPError("This SPARK client requires Antigravity ACP protocol v1.")
        session = await request("session/new", {"cwd": cwd, "mcpServers": []})
        session_id = session.get("sessionId")
        if not isinstance(session_id, str) or not session_id:
            raise ACPError("Antigravity ACP did not open a session.")
        if prompt is None:
            return {"ok": True, "protocol_version": 1, "session_created": True}

        options = {option["id"]: option for option in session.get("configOptions", [])}
        for option, desired in (("mode", "plan"), ("model", "gemini-4-hydrogen"), ("thought_level", "low")):
            setting = options.get(option, {})
            if setting.get("currentValue") == desired:
                continue
            if not any(item.get("value") == desired for item in setting.get("options", [])):
                raise ACPError(f"Antigravity ACP does not offer the required {option} setting.")
            changed = await request("session/set_config_option", {
                "sessionId": session_id, "configId": option, "value": desired,
            })
            options.update({item["id"]: item for item in changed.get("configOptions", [])})
            if options.get(option, {}).get("currentValue") != desired:
                raise ACPError(f"Antigravity ACP did not confirm the {option} setting.")
        text_prompt = (
            "Reply in text using only the information supplied below. Do not use tools. "
            'If the request lacks essential context, ask the user to supply it.\n\n' + prompt
        )
        if context:
            text_prompt += "\n\nSelected SPARK source context:\n" + context
        result = await request("session/prompt", {
            "sessionId": session_id, "prompt": [{"type": "text", "text": text_prompt}],
        })
        stop_reason = result.get("stopReason")
        answer = "".join(chunks)
        if stop_reason == "end_turn" and answer.strip():
            return {"ok": True, "model": "gemini-4-hydrogen", "text": answer}
        if permission_declined:
            raise ACPError("Antigravity requested tool access. Supply the question and needed context as text.")
        if stop_reason == "max_tokens":
            raise ACPError("Antigravity reached its output limit. Try a narrower question.")
        if stop_reason == "max_turn_requests":
            raise ACPError("Antigravity reached its request limit for this turn.")
        if stop_reason == "cancelled":
            raise ACPError("Antigravity cancelled the turn before completing the answer.")
        if stop_reason == "refusal":
            raise ACPError("Antigravity declined the request.")
        raise ACPError("Antigravity returned no text. Include the actual question and any needed context.")


def ollama_monitoring_context():
    backend = Path(__file__).resolve().parent
    selections = {
        "spark_inference_receipts.py": {"model_monitor", "record_local_completion"},
        "spark_status_routes.py": {"providers_health"},
        "spark_local_llm.py": {"health"},
    }
    sections = []
    try:
        for filename, names in selections.items():
            source = (backend / filename).read_text(encoding="utf-8-sig")
            functions = {
                node.name: ast.get_source_segment(source, node)
                for node in ast.walk(ast.parse(source))
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names
            }
            if functions.keys() != names:
                raise ACPError(f"Expected monitoring source is missing from {filename}.")
            sections.append(filename + ":\n" + "\n\n".join(functions[name] for name in sorted(names)))
    except (OSError, SyntaxError) as exc:
        raise ACPError("Could not load the selected SPARK monitoring context.") from exc
    context = "\n\n".join(sections)
    if len(context) > 12000:
        raise ACPError("The selected SPARK source context exceeds 12,000 characters.")
    return context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="Open an authenticated session without a model request.")
    action.add_argument("--prompt", help="Send one text turn to the signed-in Antigravity account.")
    parser.add_argument("--context", choices=["ollama-monitoring"],
                        help="Send the selected SPARK source excerpts to Antigravity with the prompt.")
    args = parser.parse_args()
    if args.check and args.context:
        parser.error("--context requires --prompt")
    try:
        context = ollama_monitoring_context() if args.context else None
        result = asyncio.run(AntigravityClient().run(args.prompt, context=context))
    except ACPError as error:
        print(str(error), file=sys.stderr)
        return 1
    if args.check:
        print(json.dumps(result))
    else:
        print(result["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

