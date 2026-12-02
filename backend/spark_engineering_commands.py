
"""Explicit local engineering qualification commands."""

import os
import atexit
import hashlib
import importlib.util

from pathlib import Path
from threading import RLock

EXPECTED_CONTROLLER_HASH = "3ae124499f7ea70935b3a1b4e3ae8b0e19c1f73d8bc6e736cf4273ecb81877eb"

COMMANDS = {
    "start local engineering qualification": "start",
    "check local engineering qualification status": "status"
}

def recognize(text):
    if not isinstance(text, str):
        return None

    normalized = " ".join(
        text.lower().strip().rstrip(".?!").split()
    )

    return COMMANDS.get(normalized)

class CommandBridge:

    def __init__(self, job):
        self.job = job
        self.owner = None
        self.lock = RLock()

    def handle(self, sid, action):
        with self.lock:
            if action not in ("start", "status"):
                return "DENIED: Unknown engineering command."

            if self.owner is not None and self.owner != sid:
                return "DENIED: Job belongs to another session."

            if action == "start":
                result = self.job.start()

                if result.get("status") == "RUNNING":
                    self.owner = sid
                    return (
                        "Engineering qualification RUNNING. "
                        "Local inference only."
                    )

                return (
                    "Engineering initiation: "
                    + str(result.get("status", "HOLD"))
                )

            result = self.job.status()
            status = result.get("status", "HOLD")

            if status == "READY":
                from spark_engineering_recovery import recover

                history = recover()

                if history["status"] == "HISTORICAL_PASS":
                    return (
                        "Last recorded engineering qualification PASS. "
                        "Historical evidence: 7/7 tests verified. "
                        f"Attempts: {history['attempts']}. "
                        "No active job in this controller."
                    )

                if history["status"] == "HOLD":
                    return "HOLD: Historical evidence failed validation."


            if status == "PASS":
                if (
                    result.get("verified") is True
                    and result.get("tests_passed") == 7
                ):
                    return (
                        "Engineering qualification PASS. "
                        "7/7 regression tests verified. "
                        f"Attempts: {result.get('attempts')}."
                    )

                return "HOLD: Evidence verification incomplete."

            return "Engineering qualification: " + str(status)

instance = None
instance_lock = RLock()

def handle_command(sid, action):
    global instance

    with instance_lock:
        if instance is None:
            path = (
                Path(os.environ["LOCALAPPDATA"])
                / "SPARK" / "execution"
                / "engineering_job.py"
            )

            if (
                hashlib.sha256(path.read_bytes()).hexdigest()
                != EXPECTED_CONTROLLER_HASH
            ):
                return "HOLD: Job controller integrity mismatch."

            spec = importlib.util.spec_from_file_location(
                "spark_qualified_engineering_job", path
            )

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            job = module.EngineeringJob()
            instance = CommandBridge(job)

            atexit.register(job.close)

        return instance.handle(sid, action)
