
import asyncio
import json
import os
import re
import shutil
import urllib.request
from pathlib import Path

APPROVED = {
    "list isolated chrome tabs": "list_pages",
    "list tabs in the isolated chrome test session": "list_pages",
    "show isolated chrome pages": "list_pages",
    "show available local ai models": "list_local_models",
    "which models are installed on this pc": "list_local_models",
    "check the local ollama server": "ollama_status",
}

def candidate(text):
    return isinstance(text, str) and text in APPROVED

def select_route(text):
    schema = {
        "type": "object",
        "properties": {
            "route": {
                "type": "string",
                "enum": [
                    "list_pages",
                    "list_local_models",
                    "ollama_status",
                    "none"
                ]
            }
        },
        "required": ["route"],
        "additionalProperties": False
    }

    payload = {
        "model": "omniroute-qwen:64k",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Classify the request. list_pages means list "
                    "isolated Chrome tabs; list_local_models means "
                    "installed Ollama models; ollama_status means "
                    "check local Ollama health; otherwise none."
                )
            },
            {"role": "user", "content": text}
        ],
        "format": schema,
        "think": False,
        "stream": False,
        "options": {
            "temperature": 0,
            "num_ctx": 4096,
            "num_predict": 64
        }
    }

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({})
    )

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )

    with opener.open(req, timeout=10) as response:
        data = json.load(response)

    if (data.get("done") is not True
            or data.get("done_reason") != "stop"
            or data["message"].get("tool_calls")):
        raise ValueError("Invalid model completion")

    return json.loads(data["message"]["content"])

async def chrome_pages():
    node = shutil.which("node.exe")

    package = (
        Path(os.environ["APPDATA"])
        / "npm" / "node_modules" / "chrome-devtools-mcp"
    )

    meta = json.loads(
        (package / "package.json").read_text(encoding="utf-8")
    )

    entry = (package / meta["bin"]["chrome-devtools-mcp"]).resolve()

    if not node or not entry.is_relative_to(package.resolve()):
        raise RuntimeError("MCP executable unavailable")

    process = await asyncio.create_subprocess_exec(
        node, str(entry),
        "--headless",
        "--isolated",
        "--no-usage-statistics",
        "--no-performance-crux",
        "--no-file-navigations",
        "--no-javascript-evaluation",
        "--redact-network-headers",
        "--no-category-memory",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL
    )

    async def send(message):
        process.stdin.write(
            (json.dumps(message) + "\n").encode()
        )
        await process.stdin.drain()

    async def rpc(identity, method, params):
        await send({
            "jsonrpc": "2.0",
            "id": identity,
            "method": method,
            "params": params
        })

        while True:
            line = await process.stdout.readline()

            if not line:
                raise RuntimeError("MCP disconnected")

            data = json.loads(line)

            if data.get("method") == "roots/list":
                await send({
                    "jsonrpc": "2.0",
                    "id": data["id"],
                    "result": {"roots": []}
                })
                continue

            if data.get("id") == identity:
                if "error" in data:
                    raise RuntimeError("MCP request failed")
                return data["result"]

    try:
        await rpc(1, "initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {
                "name": "spark-bounded-router",
                "version": "1.0"
            }
        })

        await send({
            "jsonrpc": "2.0",
            "method": "notifications/initialized"
        })

        result = await rpc(2, "tools/call", {
            "name": "list_pages",
            "arguments": {}
        })

        if result.get("isError"):
            raise RuntimeError("Chrome operation failed")

        content = "\n".join(
            item.get("text", "")
            for item in result.get("content", [])
            if item.get("type") == "text"
        )

        pages = re.findall(r"(?m)^\s*\d+:\s+\S+", content)

        if not pages:
            raise ValueError("Unverified Chrome result")

        return {
            "ok": True,
            "text": (
                f"The temporary isolated Chrome session has "
                f"{len(pages)} open page(s). "
                "Your personal Chrome tabs were not accessed."
            )
        }

    finally:
        process.stdin.close()

        try:
            await asyncio.wait_for(process.wait(), 3)
        except asyncio.TimeoutError:
            if process.returncode is None:
                process.kill()
            await asyncio.wait_for(process.wait(), 3)

def execute_guided(text, cli_execute):
    if not candidate(text):
        return {"ok": False, "error": "Route not approved."}

    try:
        selected = select_route(text)

        # The AI cannot expand its own permissions.
        if selected != {"route": APPROVED[text]}:
            return {
                "ok": False,
                "error": "Route validation failed."
            }

        return execute_approved(text, cli_execute)

    except Exception:
        return {
            "ok": False,
            "error": "Intelligent execution could not be verified."
        }


def execute_approved(text, cli_execute):
    if not candidate(text):
        return {"ok": False, "error": "Route not approved."}

    route = APPROVED[text]

    try:
        if route == "list_local_models":
            return cli_execute("models")

        if route == "ollama_status":
            return cli_execute("status")

        if route == "list_pages":
            factory = (
                asyncio.ProactorEventLoop
                if os.name == "nt"
                else asyncio.new_event_loop
            )

            with asyncio.Runner(loop_factory=factory) as runner:
                return runner.run(
                    asyncio.wait_for(chrome_pages(), 25)
                )

        return {"ok": False, "error": "Unsupported route."}

    except TimeoutError:
        print("[CA09D4] LOCAL_EXECUTION_TIMEOUT", flush=True)
        return {"ok": False, "error": "Local execution timed out."}

    except Exception as error:
        print(
            "[CA09D4] LOCAL_EXECUTION_ERROR",
            type(error).__name__,
            flush=True
        )

        return {
            "ok": False,
            "error": "Approved local operation failed."
        }



# CA12B: Optional measured execution evidence.
# This journal cannot grant execution authority or change routing.
from functools import wraps as _ca12_wraps

def _ca12_observed_execute(original_execute):
    @_ca12_wraps(original_execute)
    def observed(text, cli_execute):
        import time
        import sqlite3
        import uuid
        import sys

        destination = os.environ.get("SPARK_CA12_EVIDENCE_DB")

        if not destination or not candidate(text):
            return original_execute(text, cli_execute)

        started = time.perf_counter()
        result = original_execute(text, cli_execute)

        elapsed = (time.perf_counter() - started) * 1000

        try:
            path = Path(destination)
            path.parent.mkdir(parents=True, exist_ok=True)

            with sqlite3.connect(path, timeout=2) as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS execution_outcomes("
                    "id TEXT PRIMARY KEY,"
                    "route TEXT NOT NULL,"
                    "engine TEXT NOT NULL,"
                    "success INTEGER NOT NULL,"
                    "latency_ms REAL NOT NULL,"
                    "created REAL NOT NULL)"
                )

                db.execute(
                    "INSERT INTO execution_outcomes "
                    "VALUES(?,?,?,?,?,?)",
                    (
                        uuid.uuid4().hex,
                        APPROVED[text],
                        "deterministic",
                        int(isinstance(result, dict)
                            and result.get("ok") is True),
                        elapsed,
                        time.time()
                    )
                )

        except Exception:
            print(
                "[CA12B] EVIDENCE_CAPTURE_UNAVAILABLE",
                file=sys.stderr,
                flush=True
            )

        return result

    return observed

execute_approved = _ca12_observed_execute(execute_approved)
