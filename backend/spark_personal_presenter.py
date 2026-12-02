
import asyncio
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

def ok(text):
    return {"ok": True, "text": text}

def fail(text):
    return {"ok": False, "error": text}

def take_permit():
    path = (
        Path(os.environ["LOCALAPPDATA"])
        / "SPARK" / "presenter.once.json"
    )

    claimed = path.with_name(
        path.name + "." + uuid.uuid4().hex
    )

    try:
        os.replace(path, claimed)
    except OSError:
        return None

    try:
        age = time.time() - claimed.stat().st_mtime

        if not 0 <= age < 300:
            return None

        url = json.loads(
            claimed.read_text(encoding="utf-8-sig")
        )["url"]

        parsed = urlsplit(url)

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or any(c.isspace() for c in url)
        ):
            return None

        return url, time.monotonic() + 300 - age

    except Exception:
        return None

    finally:
        claimed.unlink(missing_ok=True)

def identify(result, url):
    structured = result.get("structuredContent")

    if isinstance(structured, dict):
        pages = structured.get("pages")

        if isinstance(pages, list):
            return {
                p.get("pageId", p.get("id"))
                for p in pages
                if isinstance(p, dict)
                and p.get("url") == url
                and type(p.get("pageId", p.get("id"))) is int
            }

    ids = set()

    for item in result.get("content", []):
        if item.get("type") != "text":
            continue

        for line in item.get("text", "").splitlines():
            match = re.match(
                r"^\s*(\d+):\s+(.*)$", line
            )

            if not match:
                continue

            body = match.group(2)

            if not re.search(
                r"(?:^|[\s(])" + re.escape(url)
                + r"\)?(?:\s+\[selected\])?\s*$",
                body
            ):
                continue

            urls = re.findall(
                r"https?://[^\s<>\[\]]+", body
            )

            if len(urls) == 1:
                ids.add(int(match.group(1)))

    return ids

class ChromeMCP:
    def __init__(self):
        self.process = None
        self.sequence = 0

    def send(self, message):
        self.process.stdin.write(
            json.dumps(message) + "\n"
        )
        self.process.stdin.flush()

    def rpc(self, method, params):
        self.sequence += 1
        identity = self.sequence

        self.send({
            "jsonrpc": "2.0",
            "id": identity,
            "method": method,
            "params": params
        })

        while True:
            line = self.process.stdout.readline()

            if not line:
                raise RuntimeError("MCP disconnected")

            data = json.loads(line)

            if data.get("method") == "roots/list":
                self.send({
                    "jsonrpc": "2.0",
                    "id": data["id"],
                    "result": {"roots": []}
                })
                continue

            if data.get("id") == identity:
                if "error" in data:
                    raise RuntimeError("MCP request failed")
                return data["result"]

    async def call(self, method, params, timeout=8):
        return await asyncio.wait_for(
            asyncio.to_thread(self.rpc, method, params),
            timeout
        )

    async def tool(self, name, arguments, timeout=8):
        result = await self.call(
            "tools/call",
            {"name": name, "arguments": arguments},
            timeout
        )

        if result.get("isError"):
            raise RuntimeError("Chrome operation failed")

        return result

    async def start(self):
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
            package / metadata["bin"]["chrome-devtools-mcp"]
        ).resolve()

        node = shutil.which("node.exe")

        if not node or not entry.is_relative_to(package):
            raise RuntimeError("Invalid MCP installation")

        self.process = subprocess.Popen(
            [
                node, str(entry), "--autoConnect",
                "--no-usage-statistics",
                "--no-performance-crux",
                "--no-file-navigations",
                "--no-javascript-evaluation",
                "--redact-network-headers",
                "--no-category-memory"
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            shell=False
        )

        await self.call("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {
                "name": "spark-presenter",
                "version": "1.0"
            }
        })

        self.send({
            "jsonrpc": "2.0",
            "method": "notifications/initialized"
        })

        tools = await self.call("tools/list", {})

        schema = next(
            t["inputSchema"]
            for t in tools["tools"]
            if t["name"] == "press_key"
        )

        if "pageId" not in schema.get("properties", {}):
            raise RuntimeError("Explicit targeting unavailable")

    async def inventory(self, url):
        return identify(
            await self.tool("list_pages", {}, 25),
            url
        )

    async def press(self, page_id, key="ArrowDown"):
        if key not in (
            "ArrowDown", "ArrowUp",
            "Control+Home", "Control+End"
        ):
            raise ValueError("Unsupported presenter key")

        await self.tool("press_key", {
            "pageId": page_id,
            "key": key
        })

    async def close(self):
        process = self.process

        if process is None:
            return

        if process.poll() is None:
            process.kill()

        await asyncio.to_thread(process.wait, 3)

        for stream in (process.stdin, process.stdout):
            if stream:
                stream.close()

class Presenter:
    INTERVALS = (0.65, 0.35, 0.15)

    def __init__(
        self,
        client_factory=ChromeMCP,
        permit=take_permit
    ):
        self.client_factory = client_factory
        self.permit = permit
        self.task = None
        self.owner = None
        self.paused = False
        self.speed = 1
        self.lock = asyncio.Lock()
        self.direction = "down"
        self.client = None
        self.target = None
        self.target_url = None
        self.valid = None

    def active(self):
        return (
            self.task is not None
            and not self.task.done()
        )

    async def stop(self, sid):
        if sid != self.owner or not self.active():
            return False

        task = self.task
        task.cancel()

        await asyncio.gather(
            task, return_exceptions=True
        )

        return True

    async def worker(self, url, deadline, auth, ready):
        client = None

        def valid():
            return auth() and time.monotonic() < deadline

        try:
            if not valid():
                return

            client = self.client_factory()
            await client.start()

            ids = await client.inventory(url)

            if len(ids) != 1:
                raise RuntimeError("Target missing or ambiguous")

            target = next(iter(ids))
            self.client = client
            self.target = target
            self.target_url = url
            self.valid = valid

            while valid():
                if self.paused:
                    await asyncio.sleep(0.2)
                    continue

                async with self.lock:
                    if self.paused:
                        continue

                    if not valid():
                        break

                    if await client.inventory(url) != {target}:
                        raise RuntimeError("Target changed")

                    if not valid():
                        break

                    key = (
                        "ArrowUp"
                        if self.direction == "up"
                        else "ArrowDown"
                    )
                    await client.press(target, key)

                    if not ready.done():
                        ready.set_result(True)

                await asyncio.sleep(
                    self.INTERVALS[self.speed]
                )

        except asyncio.CancelledError:
            raise

        except Exception as error:
            print(
                "[PRESENTER] HOLD",
                type(error).__name__,
                flush=True
            )

        finally:
            self.client = None
            self.target = None
            self.target_url = None
            self.valid = None

            if client is not None:
                try:
                    await client.close()
                except Exception:
                    print("[PRESENTER] CLEANUP_HOLD", flush=True)

            if not ready.done():
                ready.set_result(False)

            print("[PRESENTER] SESSION_ENDED", flush=True)

    async def command(self, sid, action, auth):
        if not auth():
            return fail("Presenter authorization denied.")

        if action == "start":
            if self.active():
                return fail("A presenter session is already active.")

            permit = self.permit()

            if permit is None:
                return fail("Authorize one Chrome presenter tab first.")

            url, deadline = permit

            self.owner = sid
            self.paused = False
            self.speed = 1
            self.direction = "down"

            ready = asyncio.get_running_loop().create_future()

            self.task = asyncio.create_task(
                self.worker(url, deadline, auth, ready)
            )

            try:
                started = await asyncio.wait_for(
                    asyncio.shield(ready), 40
                )

                if started:
                    return ok("Presenter started on the authorized tab.")

            except asyncio.TimeoutError:
                await self.stop(sid)

            except asyncio.CancelledError:
                await self.stop(sid)
                raise

            return fail("Presenter could not be verified.")

        if sid != self.owner or not self.active():
            return fail("No authorized presenter session is active.")

        if action == "stop":
            await self.stop(sid)
            return ok("Presenter stopped.")

        if action in ("up", "down"):
            async with self.lock:
                if not self.active() or not auth():
                    return fail("Presenter authorization ended.")

                self.direction = action
                self.paused = False

            return ok(f"Scrolling {action}.")

        if action == "smooth":
            self.speed = 0
            self.paused = False
            return ok("Slow continuous scrolling enabled.")

        if action in ("top", "bottom"):
            self.paused = True

            try:
                async with self.lock:
                    client = self.client
                    target = self.target

                    if (
                        not self.active()
                        or not client
                        or target is None
                        or not self.valid
                        or not self.valid()
                        or not auth()
                    ):
                        raise RuntimeError("Authorization ended")

                    ids = await client.inventory(self.target_url)

                    if ids != {target}:
                        raise RuntimeError("Target changed")

                    if not self.valid() or not auth():
                        raise RuntimeError("Authorization ended")

                    key = (
                        "Control+Home"
                        if action == "top"
                        else "Control+End"
                    )

                    await client.press(target, key)

                return ok(
                    f"Jump to {action} sent. Presenter holding."
                )

            except Exception:
                await self.stop(sid)
                return fail("Presenter jump could not be verified.")

        if action == "pause":
            self.paused = True

            async with self.lock:
                pass

            return ok("Presenter paused.")

        if action == "resume":
            self.paused = False
            return ok("Presenter resumed.")

        if action == "faster":
            self.speed = min(
                len(self.INTERVALS) - 1,
                self.speed + 1
            )
            return ok("Presenter speed increased.")

        if action == "slower":
            self.speed = max(0, self.speed - 1)
            return ok("Presenter speed reduced.")

        return fail("Unsupported presenter command.")

controller = Presenter()
