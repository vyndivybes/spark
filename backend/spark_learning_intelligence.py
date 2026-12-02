
import os
import json
import sqlite3
import hashlib
from pathlib import Path
from contextlib import closing

def recognize(text):
    return (
        isinstance(text, str)
        and text.strip().rstrip(".?!").lower()
        == "report cognitive intelligence"
    )

def inspect_learning(root):

    root = Path(root)
    database = root / "learning.sqlite"

    if not database.is_file():
        raise ValueError("Learning database missing")

    with closing(sqlite3.connect(
        database.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as db:

        db.execute("BEGIN")

        if db.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] != "ok":
            raise ValueError("Database integrity failed")

        rows = db.execute(
            "SELECT task,engine,status,evidence FROM outcomes"
        ).fetchall()

    receipts = {}
    verified = 0

    for path in sorted(
        (root / "live-outcomes").glob("*.json")
    ):
        raw = path.read_bytes()

        if len(raw) > 1048576:
            raise ValueError("Oversized receipt")

        digest = hashlib.sha256(raw).hexdigest()

        if path.stem != digest:
            raise ValueError("Evidence hash mismatch")

        receipt = json.loads(raw)

        if (
            receipt.get("execution_authorized") is not False
            or receipt.get("source") != "live_adaptive_qualification"
        ):
            raise ValueError("Invalid receipt")

        expected = sorted(
            (r["task"], r["engine"], r["status"])
            for r in receipt["results"]
        )

        actual = sorted(
            row[:3] for row in rows
            if row[3] == digest
        )

        if not expected or actual != expected:
            raise ValueError("Receipt readback mismatch")

        receipts[digest] = True
        verified += len(actual)

    engines = {}

    for task, engine, status, digest in rows:

        if status not in ("PASS", "FAIL", "HOLD"):
            raise ValueError("Invalid outcome")

        entry = engines.setdefault(
            engine, {"PASS": 0, "FAIL": 0, "HOLD": 0}
        )

        entry[status] += 1

    comparisons = []

    for i in range(1, 7):

        task = f"QA{i:02d}"

        local = [
            row[2] for row in rows
            if row[0] == task and row[1] == "ollama"
        ]

        cloud = [
            row[2] for row in rows
            if row[0] == task and row[1] == "nemotron_free"
        ]

        if len(local) == len(cloud) == 1:
            comparisons.append({
                "case": task,
                "local": local[0],
                "cloud": cloud[0]
            })

    return {
        "total": len(rows),
        "receipt_matched": verified,
        "historical_or_unlinked": len(rows) - verified,
        "engines": engines,
        "comparisons": comparisons,
        "review_required": sorted({
            row[0] for row in rows
            if row[2] in ("FAIL", "HOLD")
        }),
        "policy_change": False,
        "execution_authorized": False
    }

def learning_report():

    try:
        root = (
            Path(os.environ["LOCALAPPDATA"])
            / "SPARK" / "q110"
        )

        data = inspect_learning(root)
        pairs = data["comparisons"]

        messages = [
            "Cognitive intelligence report.",
            f'{data["total"]} stored outcomes.',
            f'{data["receipt_matched"]} receipt-matched outcomes.',
            f'{data["historical_or_unlinked"]} historical or unlinked outcomes.'
        ]

        if pairs:
            local = sum(p["local"] == "PASS" for p in pairs)
            cloud = sum(p["cloud"] == "PASS" for p in pairs)

            messages.append(
                f"Historical paired benchmark: Ollama {local}/{len(pairs)}, "
                f"Nemotron free {cloud}/{len(pairs)}."
            )

        messages.append(
            "Review cases: " +
            (", ".join(data["review_required"]) or "none") + "."
        )

        messages.append(
            "Recommendation: retain governed routing, use deterministic "
            "rules for critical calculations, and review failed cases "
            "before changing model policy."
        )

        messages.append(
            "No automatic policy change or business execution authorized."
        )

        return " ".join(messages)

    except Exception:
        return "HOLD: Cognitive learning evidence verification failed."


async def cognitive_voice_answer(loop, tool, args):

    import re
    import asyncio

    text = getattr(loop, "_user_utterance", "")

    if not isinstance(text, str):
        text = ""

    normalized = " ".join(
        re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()
    )

    for prefix in ("spark ", "jarvis "):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break

    commands = {
        "report cognitive intelligence",
        "report your cognitive intelligence",
        "report your cognitive intelligence using your verified execution memory"
    }

    if tool == "ask_hermes_experience" and normalized in commands:

        callback = getattr(loop, "on_hermes_query", None)

        if callback is None:
            return "HOLD: Cognitive voice interface unavailable."

        try:
            loop._graphify_dispatched = True

            print("[QB1-R1] COGNITIVE_INTENT_SELECTED", flush=True)

            return await asyncio.wait_for(
                callback("cognitive_report"), timeout=35
            )

        except Exception:
            return "HOLD: Cognitive voice report unavailable."

    return await loop.answer_mcp_tool(tool, args)
