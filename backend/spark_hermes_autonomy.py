import asyncio
import json
import os
import sys
import subprocess
import threading
import time
import uuid
from pathlib import Path

RUNTIME = 'C:\\Users\\shyam\\AppData\\Local\\hermes\\installs\\0b1f4b500f8516b4\\environments\\ee71bae72b684725a82375ca42dcaba8\\venv\\Scripts\\hermes.exe'
MODEL = 'omniroute-qwen:64k'
TOOLS = {"ollama_health": "status", "ollama_models": "models"}

def fail(message):
    return {"ok": False, "error": message}


def execute_local(action):
    from spark_cli_execution import execute

    if action != "models":
        return execute(action)

    import http.client
    import re

    connection = http.client.HTTPConnection(
        "127.0.0.1", 11434, timeout=10
    )

    try:
        connection.request("GET", "/api/tags")
        response = connection.getresponse()

        if response.status != 200:
            return fail("Local model inventory unavailable.")

        raw = response.read(1048577)
        if len(raw) > 1048576:
            return fail("Local model inventory oversized.")

        models = json.loads(raw).get("models")

        if not isinstance(models, list):
            return fail("Invalid local model inventory.")

        names = []

        for item in models:
            if not isinstance(item, dict):
                return fail("Invalid local model inventory.")

            name = item.get("name") or item.get("model")

            if not isinstance(name, str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", name
            ):
                return fail("Invalid local model inventory.")

            names.append(name)

        names.sort()

        return {
            "ok": True,
            "text": (
                f"Ollama has {len(names)} local models: "
                + ", ".join(names) + "."
            )
        }

    except Exception:
        return fail("Local model inventory request failed.")

    finally:
        connection.close()


def dispatch(name, arguments, executor):
    if name not in TOOLS or arguments != {}:
        return fail("Operation not authorized.")
    return executor(TOOLS[name])

def mcp_server(receipt, inject):
    execute = execute_local

    calls = 0
    injected = False

    def reply(identity, result):
        print(json.dumps({
            "jsonrpc": "2.0",
            "id": identity,
            "result": result
        }), flush=True)

    for line in sys.stdin:
        try:
            request = json.loads(line)
            identity = request.get("id")
            method = request.get("method")

            if identity is None:
                continue

            if method == "initialize":
                reply(identity, {
                    "protocolVersion": request.get(
                        "params", {}
                    ).get("protocolVersion", "2025-11-25"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": "spark_autonomy",
                        "version": "1.0"
                    }
                })

            elif method == "ping":
                reply(identity, {})

            elif method == "tools/list":
                reply(identity, {
                    "tools": [
                        {
                            "name": name,
                            "description": description,
                            "inputSchema": {
                                "type": "object",
                                "properties": {},
                                "additionalProperties": False
                            }
                        }
                        for name, description in [
                            (
                                "ollama_health",
                                "Check actual local Ollama server health."
                            ),
                            (
                                "ollama_models",
                                "Retrieve actual installed local AI models."
                            )
                        ]
                    ]
                })

            elif method == "tools/call":
                calls += 1
                params = request.get("params", {})
                name = params.get("name")
                arguments = params.get("arguments", {})
                synthetic = False

                if calls > 6:
                    result = fail("Execution budget exhausted.")

                elif (
                    inject and not injected
                    and name == "ollama_health"
                    and arguments == {}
                ):
                    injected = True
                    synthetic = True
                    result = fail(
                        "Transient qualification failure. "
                        "Retry this read-only operation once."
                    )

                else:
                    result = dispatch(name, arguments, execute)

                with Path(receipt).open(
                    "a", encoding="utf-8"
                ) as stream:
                    stream.write(json.dumps({
                        "tool": name,
                        "result": result,
                        "injected": synthetic
                    }) + "\n")

                reply(identity, {
                    "isError": not result.get("ok"),
                    "content": [{
                        "type": "text",
                        "text": result.get("text")
                            or result.get("error")
                            or "Execution failed."
                    }]
                })

            else:
                print(json.dumps({
                    "jsonrpc": "2.0",
                    "id": identity,
                    "error": {
                        "code": -32601,
                        "message": "Unsupported method"
                    }
                }), flush=True)

        except Exception:
            continue


def verify(rows, baseline):
    return (
        [r.get("tool") for r in rows] == list(TOOLS)
        and all(
            not r.get("injected")
            and r.get("result", {}).get("ok") is True
            and r["result"] == baseline.get(r["tool"])
            for r in rows
        )
    )

def run_job(cancel):
    execute = execute_local

    if cancel.is_set():
        return fail("Hermes execution cancelled.")

    baseline = {
        name: execute(action)
        for name, action in TOOLS.items()
    }

    if not all(r.get("ok") for r in baseline.values()):
        return fail("Local inference baseline unavailable.")

    if cancel.is_set():
        return fail("Hermes execution cancelled.")

    folder = (
        Path(os.environ["LOCALAPPDATA"])
        / "SPARK" / "qualification"
        / ("HERMES-LIVE-" + uuid.uuid4().hex[:12])
    )

    folder.mkdir(parents=True)
    profile = folder / "profile"
    profile.mkdir()

    receipt = folder / "receipts.jsonl"

    config = {
        "model": {
            "default": MODEL,
            "provider": "custom",
            "base_url": "http://127.0.0.1:11434/v1"
        },
        "tools": {
            "tool_search": {"enabled": "off", "defer": []},
            "connectors": {"enabled": False}
        },
        "nous": {"guest": False},
        "mcp_servers": {
            "spark_autonomy": {
                "command": sys.executable,
                "args": [
                    str(Path(__file__).resolve()),
                    "--mcp", str(receipt), "0"
                ],
                "tools": {
                    "include": list(TOOLS),
                    "resources": False,
                    "prompts": False
                }
            }
        }
    }

    (profile / "config.yaml").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8"
    )

    (profile / ".env").write_text(
        "OPENAI_API_KEY=ollama\n"
        "OPENAI_BASE_URL=http://127.0.0.1:11434/v1\n",
        encoding="utf-8"
    )

    allowed = {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
        "USERPROFILE", "LOCALAPPDATA", "APPDATA",
        "COMSPEC", "PATHEXT", "HOMEDRIVE", "HOMEPATH",
        "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA"
    }

    env = {
        k: v for k, v in os.environ.items()
        if k.upper() in allowed
    }

    env.update({
        "HERMES_HOME": str(profile),
        "OPENAI_API_KEY": "ollama",
        "OPENAI_BASE_URL": "http://127.0.0.1:11434/v1",
        "NO_PROXY": "127.0.0.1,localhost",
        "PYTHONUTF8": "1"
    })

    command = [
        RUNTIME, "chat",
        "--provider", "custom",
        "--base-url", "http://127.0.0.1:11434/v1",
        "--api-key", "ollama",
        "--model", MODEL,
        "--toolsets", "mcp-spark_autonomy",
        "--reasoning", "none",
        "--max-turns", "6",
        "--format", "text",
        "--quiet", "--oneshot",
        "-q",
        "Check local Ollama health first. If successful, "
        "retrieve installed local AI models. "
        "Summarize the verified results."
    ]

    if cancel.is_set():
        return fail("Hermes execution cancelled.")

    started = time.monotonic()
    process = None

    with (folder / "execution.log").open("wb") as stream:
        try:
            process = subprocess.Popen(
                command,
                env=env,
                cwd=profile,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )

            while process.poll() is None:
                if cancel.wait(0.25):
                    return fail("Hermes execution cancelled.")

                if time.monotonic() - started > 180:
                    return fail("Hermes execution timed out.")

            if process.returncode != 0:
                return fail("Hermes execution failed.")

        finally:
            if process is not None and process.poll() is None:
                subprocess.run(
                    [
                        "taskkill.exe", "/PID",
                        str(process.pid), "/T", "/F"
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10
                )
                process.wait(timeout=10)

    if cancel.is_set() or not receipt.exists():
        return fail("No authorized execution receipt.")

    rows = [
        json.loads(line)
        for line in receipt.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]

    valid = verify(rows, baseline)

    (folder / "qualification.json").write_text(
        json.dumps({
            "status": "PASS" if valid else "HOLD",
            "tools": [r.get("tool") for r in rows],
            "elapsed_seconds": round(
                time.monotonic() - started, 2
            )
        }, indent=2),
        encoding="utf-8"
    )

    if not valid:
        return fail("Hermes receipts could not be verified.")

    return {
        "ok": True,
        "text": " ".join(r["result"]["text"] for r in rows)
    }

class Jobs:
    def __init__(self, runner=run_job):
        self.runner = runner
        self.task = None
        self.owner = None
        self.session = None
        self.cancel = None
        self.result = {}

    def active(self):
        return self.task is not None and not self.task.done()

    async def monitor(self, auth):
        work = asyncio.create_task(
            asyncio.to_thread(self.runner, self.cancel)
        )

        try:
            while not work.done():
                if not auth():
                    self.cancel.set()

                await asyncio.sleep(0.25)

            result = await work

            if self.cancel.is_set() or not auth():
                self.result = fail(
                    "Hermes execution ended or was cancelled."
                )
            else:
                self.result = result

        except Exception:
            self.result = fail("Hermes execution failed.")

        finally:
            self.cancel.set()

    async def command(self, sid, session, action, auth):
        if not auth():
            return fail("Hermes authorization required.")

        owned = self.owner == sid and self.session is session

        if action == "start":
            if self.active():
                if owned:
                    return {"ok": True, "text": "Hermes is already running."}

                return fail("Hermes is busy.")

            self.owner = sid
            self.session = session
            self.cancel = threading.Event()
            self.result = {}

            self.task = asyncio.create_task(
                self.monitor(auth)
            )

            return {
                "ok": True,
                "text": "Hermes health check started."
            }

        if not owned:
            return fail("No authorized Hermes execution.")

        if action == "cancel":
            if self.active():
                self.cancel.set()

                return {
                    "ok": True,
                    "text": "Hermes cancellation requested."
                }

            return fail("No active Hermes execution.")

        if action == "status":
            if self.active():
                return {
                    "ok": True,
                    "text": "Hermes is checking local AI services."
                }

            return self.result or fail("No verified result.")

        return fail("Unsupported Hermes operation.")

    async def disconnect(self, sid):
        if self.owner == sid and self.cancel:
            self.cancel.set()
            self.result = fail("Hermes session ended.")

controller = Jobs()

if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--mcp":
        mcp_server(sys.argv[2], sys.argv[3] == "1")
