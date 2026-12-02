
"""Read-only recovery of historical synthetic engineering evidence."""

import os
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

EXPECTED = [
    ([10,100,50],1050),
    ([5,200,0],1000),
    ([0,500,100],100),
    ([1,1,1],2),
    ([7,113,29],820),
    ([25,80,15],2015),
    ([0,0,0],0)
]

def recover(root=None):
    if root is None:
        root = (
            Path(os.environ["LOCALAPPDATA"])
            / "spark-qualification" / "OM10-E"
        )

    try:
        root = Path(root).resolve()

        files = list(root.glob("*/qualification.json"))

        if not files:
            return {"status": "READY"}

        path = max(files, key=lambda p: p.stat().st_mtime_ns)

        if not path.resolve().is_relative_to(root):
            raise ValueError("Evidence outside approved root")

        if path.stat().st_size > 262144:
            raise ValueError("Evidence too large")

        raw = path.read_bytes()
        report = json.loads(raw)

        attempts = report["attempts"]
        first, last = attempts[0], attempts[-1]

        if not all([
            report["stage"] == "OM10-E2-E5",
            report["status"] == "PASS",
            report["cloud_enabled"] is False,
            report["repository_modified"] is False,
            2 <= len(attempts) <= 3,
            first["origin"] == "injected_fixture",
            first["status"] == "RETRY",
            last["origin"] == "ollama",
            last["status"] == "PASS",
            bool(last["feedback"]),
            report["accepted_candidate"] ==
                "quantity * unit_cost + setup_fee",
            last["candidate"] == report["accepted_candidate"],
            len(last["training"]) == 4,
            len(last["unseen"]) == 3
        ]):
            raise ValueError("Evidence acceptance failed")

        rows = last["training"] + last["unseen"]

        for row, (inputs, expected) in zip(rows, EXPECTED):
            quantity, unit_cost, setup_fee = inputs

            if not all([
                row["inputs"] == inputs,
                type(row["actual"]) is int,
                type(row["expected"]) is int,
                row["actual"] == quantity * unit_cost + setup_fee,
                row["expected"] == expected,
                row["pass"] is True
            ]):
                raise ValueError("Regression evidence invalid")

        return {
            "status": "HISTORICAL_PASS",
            "tests_passed": 7,
            "attempts": len(attempts),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "recorded_at": datetime.fromtimestamp(
                path.stat().st_mtime, timezone.utc
            ).astimezone().isoformat()
        }

    except Exception:
        return {"status": "HOLD"}
