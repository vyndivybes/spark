
import json
import re
import shutil
import subprocess

COMMANDS = {
    "run hermes health check": "hermes:start",
    "run hermes local execution qualification": "hermes:start",
    "check hermes execution status": "hermes:status",
    "show hermes execution status": "hermes:status",
    "hermes execution status": "hermes:status",
    "cancel hermes execution": "hermes:cancel",
    'scroll up': 'presenter:up',
    'go up': 'presenter:up',
    'scroll upwards': 'presenter:up',
    'scroll down': 'presenter:down',
    'go down': 'presenter:down',
    'scroll downwards': 'presenter:down',
    'go to the top': 'presenter:top',
    'go to top': 'presenter:top',
    'scroll to the top': 'presenter:top',
    'go to the bottom': 'presenter:bottom',
    'go to bottom': 'presenter:bottom',
    'scroll to the bottom': 'presenter:bottom',
    'hold': 'presenter:pause',
    'hold here': 'presenter:pause',
    'pause scrolling': 'presenter:pause',
    'smoothly scroll': 'presenter:smooth',
    'scroll smoothly': 'presenter:smooth',
    'slowly scroll': 'presenter:smooth',
    'scroll slowly': 'presenter:smooth',
    'keep scrolling': 'presenter:resume',
    'continue scrolling': 'presenter:resume',
    'resume scrolling': 'presenter:resume',
    'scroll a little faster': 'presenter:faster',
    'scroll a little slower': 'presenter:slower',
    'stop scrolling': 'presenter:stop',
    "start presenter": "presenter:start",
    "pause presenter": "presenter:pause",
    "resume presenter": "presenter:resume",
    "stop presenter": "presenter:stop",
    "scroll faster": "presenter:faster",
    "scroll slower": "presenter:slower",

    "check ollama status": "status",
    "check olaama status": "status",
    "ollama status": "status",
    "is ollama running": "status",
    "list local models": "models",
    "list ollama models": "models",
    "what local models are available": "models",
}

def recognize(text):
    if not isinstance(text, str):
        return None
    text = text.lower().strip().rstrip(".?!")
    text = re.sub(r"^(?:spark|jarvis)[, ]+", "", text)
    from spark_bounded_router import candidate
    if candidate(text):
        return "approved:" + text
    if text == "count my personal chrome tabs":
        return "personal_chrome_count"
    return COMMANDS.get(text)

def execute(action):
    if action == "personal_chrome_count":
        from spark_personal_chrome import execute as personal
        return personal()

    if isinstance(action, str) and action.startswith("approved:"):
        from spark_bounded_router import execute_approved
        print("[CA09D4] APPROVED_FAST_PATH", flush=True)
        return execute_approved(action[9:], execute)

    if isinstance(action, str) and action.startswith("guided:"):
        from spark_bounded_router import execute_guided
        return execute_guided(action[7:], execute)

    allowed = {
        "status": ["server", "status"],
        "models": ["model", "list"],
    }

    if action not in allowed:
        return {"ok": False, "error": "Unsupported CLI operation."}

    exe = shutil.which("cli-anything-ollama")

    if not exe:
        return {"ok": False, "error": "Ollama CLI harness unavailable."}

    try:
        p = subprocess.run(
            [exe, "--json", "--host",
             "http://127.0.0.1:11434", *allowed[action]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            shell=False
        )

        if p.returncode != 0:
            return {"ok": False, "error": "Ollama CLI execution failed."}

        data = json.loads(p.stdout)

        if action == "status" and data.get("status") == "ok":
            return {"ok": True, "text": "Ollama is running."}

        if action == "models":
            models = data.get("models")
            if isinstance(models, list):
                names = [
                    m.get("name") or m.get("model")
                    for m in models if isinstance(m, dict)
                ]
                if len(names) != len(models) or any(
                    not isinstance(n, str) or not re.fullmatch(
                        r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", n
                    )
                    for n in names
                ):
                    return {
                        "ok": False,
                        "error": "Invalid local model inventory."
                    }
                return {
                    "ok": True,
                    "text": (
                        f"Ollama has {len(models)} local models: "
                        + ", ".join(names) + "."
                    )
                }

        return {"ok": False, "error": "CLI response could not be verified."}

    except Exception:
        return {"ok": False, "error": "Local CLI operation failed."}


def execute_observed(action, destination):
    """Record bounded cockpit operations without storing command or reply text."""
    from contextlib import closing
    import logging
    from pathlib import Path
    import sqlite3
    import time
    import uuid

    from spark_bounded_router import APPROVED

    route = {"status": "ollama_status", "models": "list_local_models"}.get(action)
    if action.startswith("approved:"):
        route = APPROVED.get(action.removeprefix("approved:"))
    if route not in {"ollama_status", "list_local_models", "list_pages"}:
        return execute(action)

    receipt_id = uuid.uuid4().hex
    started = time.perf_counter()
    result = execute(action)
    latency_ms = (time.perf_counter() - started) * 1000
    try:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=2)) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS execution_outcomes(
                    id TEXT PRIMARY KEY, route TEXT NOT NULL, engine TEXT NOT NULL,
                    success INTEGER NOT NULL, latency_ms REAL NOT NULL,
                    created REAL NOT NULL, provenance TEXT NOT NULL
                )"""
            )
            db.execute(
                """INSERT INTO execution_outcomes
                    (id, route, engine, success, latency_ms, created, provenance)
                    VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING""",
                (receipt_id, route, "deterministic", int(result.get("ok") is True),
                 latency_ms, time.time(), "cockpit_local_cli"),
            )
    except (OSError, sqlite3.Error):
        logging.getLogger(__name__).warning("Cockpit execution journal unavailable")
    return result
