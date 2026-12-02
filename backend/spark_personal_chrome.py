
import os
import re
import json
import time
import uuid
import shutil
import asyncio
from pathlib import Path

def permit_path():
    return (
        Path(os.environ["LOCALAPPDATA"])
        / "SPARK"
        / "personal-chrome.once"
    )

def consume_permit():
    permit = permit_path()

    claimed = permit.with_name(
        permit.name + "." + uuid.uuid4().hex
    )

    try:
        os.replace(permit, claimed)
    except OSError:
        return False

    try:
        modified_ns = claimed.stat().st_mtime_ns
        age_ns = time.time_ns() - modified_ns
        return 0 <= age_ns <= 300_000_000_000
    except OSError:
        return False
    finally:
        claimed.unlink(missing_ok=True)

async def read_count():
    node = shutil.which("node.exe")

    package = (
        Path(os.environ["APPDATA"])
        / "npm" / "node_modules"
        / "chrome-devtools-mcp"
    ).resolve()

    metadata = json.loads(
        (package / "package.json").read_text(
            encoding="utf-8"
        )
    )

    entry = (
        package
        / metadata["bin"]["chrome-devtools-mcp"]
    ).resolve()

    if not node or not entry.is_relative_to(package):
        raise RuntimeError("Invalid MCP installation")

    process = await asyncio.create_subprocess_exec(
        node, str(entry),
        "--autoConnect",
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
                "name": "spark-personal-chrome",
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
            raise RuntimeError("Chrome access failed")

        content = "\n".join(
            item.get("text", "")
            for item in result.get("content", [])
            if item.get("type") == "text"
        )

        pages = re.findall(
            r"(?m)^\s*\d+:\s+\S+",
            content
        )

        if not pages:
            raise RuntimeError("Unverified inventory")

        return len(pages)

    finally:
        process.stdin.close()

        try:
            await asyncio.wait_for(process.wait(), 3)
        except asyncio.TimeoutError:
            if process.returncode is None:
                process.kill()
            await process.wait()

def execute():
    try:
        if not consume_permit():
            return {
                "ok": False,
                "error": "Personal Chrome access is not authorized. Enable one-time access first."
            }

        factory = (
            asyncio.ProactorEventLoop
            if os.name == "nt"
            else asyncio.new_event_loop
        )

        with asyncio.Runner(loop_factory=factory) as runner:
            count = runner.run(
                asyncio.wait_for(read_count(), 30)
            )

        if type(count) is not int or count < 1:
            raise RuntimeError("Invalid inventory")

        print("[CA10B3] PERSONAL_CHROME_COUNT_PASS", flush=True)

        return {
            "ok": True,
            "text": f"Your personal Chrome session has {count} open tabs."
        }

    except Exception as error:
        print(
            "[CA10B3] PERSONAL_CHROME_HOLD",
            type(error).__name__,
            flush=True
        )

        return {
            "ok": False,
            "error": "Personal Chrome access could not be verified."
        }
