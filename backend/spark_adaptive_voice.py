
import os
import sys
import json
import hashlib
import threading
import subprocess
from pathlib import Path

LOCK = threading.Lock()

EXPECTED = {
    "manufacturing": ("deterministic", 16),
    "inventory": ("deterministic", 15),
    "finance": ("deterministic", 125000),
    "quality": ("quality_rules", "QUARANTINE"),
    "planning": ("ollama", "A,B,C")
}

PINNED = {'qa_execution.py': 'ca460fc68ff20682da18e6cf74385b12c97b5b7ca72622a57c70dd8375632638', 'qa_adaptive_router.py': '4321b736fe04780ed4e2312e0aa8f1e9ab6a6b1036b2c5fe0f4d813b2e587461'}

def recognize(text):
    return (
        isinstance(text, str)
        and " ".join(
            text.strip().rstrip(".?!").lower().split()
        ) == "run adaptive intelligence qualification"
    )

def summarize(code, output):
    try:
        if code != 0:
            raise ValueError()

        rows = [
            json.loads(line)
            for line in output.splitlines()
            if line.startswith("{")
        ]

        if len(rows) != len(EXPECTED):
            raise ValueError()

        seen = set()

        for row in rows:
            case = row["case"]
            engine, expected = EXPECTED[case]
            actual = row["actual"]

            if isinstance(actual, str):
                actual = actual.replace(" ", "")

            if (
                case in seen
                or row["status"] != "PASS"
                or row["engine"] != engine
                or row["execution_authorized"] is not False
                or type(actual) is not type(expected)
                or actual != expected
            ):
                raise ValueError()

            seen.add(case)

        if seen != set(EXPECTED):
            raise ValueError()

        return (
            "Adaptive intelligence qualification PASS. "
            "5/5 local synthetic scenarios verified. "
            "No business action was authorized."
        )

    except Exception:
        return "HOLD: Adaptive execution evidence invalid."


def retain_result(code, output, root):
    import sqlite3
    import uuid
    from datetime import datetime
    from contextlib import closing

    root = Path(root)
    result = summarize(code, output)
    passed = result.startswith(
        "Adaptive intelligence qualification PASS."
    )

    rows = []

    if passed:
        for line in output.splitlines():
            if line.startswith("{"):
                item = json.loads(line)
                rows.append({
                    "task": item["case"],
                    "engine": item["engine"],
                    "status": "PASS",
                    "actual": item["actual"]
                })
    else:
        rows.append({
            "task": "adaptive_qualification",
            "engine": "local_bridge",
            "status": "HOLD"
        })

    now = datetime.now().astimezone().isoformat()

    receipt = {
        "run_id": uuid.uuid4().hex,
        "timestamp": now,
        "source": "live_adaptive_qualification",
        "execution_authorized": False,
        "stdout_sha256": hashlib.sha256(
            output.encode("utf-8")
        ).hexdigest(),
        "results": rows
    }

    folder = root / "live-outcomes"
    folder.mkdir(exist_ok=True)

    raw = json.dumps(
        receipt, sort_keys=True, indent=2
    ).encode("utf-8")

    digest = hashlib.sha256(raw).hexdigest()

    evidence = folder / (digest + ".json")

    with evidence.open("xb") as file:
        file.write(raw)

    database = root / "learning.sqlite"

    with closing(sqlite3.connect(
        database.resolve().as_uri() + "?mode=rw",
        uri=True
    )) as db, db:

        db.executemany(
            "INSERT INTO outcomes VALUES (?, ?, ?, ?, ?)",
            [
                (
                    row["task"], row["engine"],
                    row["status"], digest, now
                )
                for row in rows
            ]
        )

        count = db.execute(
            "SELECT COUNT(*) FROM outcomes WHERE evidence=?",
            (digest,)
        ).fetchone()[0]

        if count != len(rows):
            raise RuntimeError("Outcome readback failed")

    print("[QA6] OUTCOME_MEMORY_SAVED:", count, flush=True)

    return result + " Execution memory saved."


def run_qualification():

    if not LOCK.acquire(blocking=False):
        return "HOLD: Qualification already running."

    try:
        root = (
            Path(os.environ["LOCALAPPDATA"])
            / "SPARK" / "q110"
        )

        for name, digest in PINNED.items():
            path = root / name

            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                return "HOLD: Execution module revision changed."

        allowed = {
            "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
            "USERPROFILE", "LOCALAPPDATA", "APPDATA"
        }

        env = {
            k: v for k, v in os.environ.items()
            if k.upper() in allowed
        }

        env["PYTHONIOENCODING"] = "utf-8"

        result = subprocess.run(
            [sys.executable, str(root / "qa_execution.py")],
            cwd=root,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=150
        )

        return retain_result(result.returncode, result.stdout, root)

    except Exception:
        return "HOLD: Adaptive execution unavailable."

    finally:
        LOCK.release()
