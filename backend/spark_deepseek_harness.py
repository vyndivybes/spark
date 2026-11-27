"""DeepSeek Harness (dsh) local runtime detector and launcher for SPARK."""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any, Optional

MAX_HEADLESS_OUTPUT = 200_000
_SECRET_RE = re.compile(
    r"([A-Za-z0-9_]*(?:api_key|apikey|token|secret|password|authorization)[A-Za-z0-9_]*)"
    r"\s*[=:]\s*[\"']?\S[^\s\"']*",
    re.I,
)


def _mask_secrets(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return _SECRET_RE.sub(lambda m: m.group(1) + "=<redacted>", text)


def find_dsh_binary() -> Optional[str]:
    found = shutil.which("dsh") or shutil.which("dsh.cmd")
    if found:
        return found
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidate = Path(appdata) / "npm" / "dsh.cmd"
        if candidate.is_file():
            return str(candidate)
    return None


def is_port_listening(port: int = 3080, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def get_dsh_version(binary: Optional[str] = None) -> Optional[str]:
    exe = binary or find_dsh_binary()
    if not exe:
        return None
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5.0, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().splitlines()[-1].strip()
    except Exception:
        pass
    return None


def deepseek_harness_status(port: int = 3080) -> dict[str, Any]:
    exe = find_dsh_binary()
    version = get_dsh_version(exe) if exe else None
    running = is_port_listening(port)
    return {
        "installed": bool(exe),
        "version": version,
        "running": running,
        "port": port,
        "url": f"http://127.0.0.1:{port}",
    }


def start_deepseek_harness(port: int = 3080) -> dict[str, Any]:
    exe = find_dsh_binary()
    if not exe:
        return {"ok": False, "error": "DeepSeek Harness (dsh) is not installed."}
    if is_port_listening(port):
        return {"ok": True, "already_running": True, **deepseek_harness_status(port)}
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [exe, "web", "--no-open"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    return {"ok": True, "already_running": False, **deepseek_harness_status(port)}


def run_deepseek_harness_headless(
    prompt: str,
    cwd: Optional[str] = None,
    timeout: float = 180.0,
    runner: Any = None,
) -> dict[str, Any]:
    """Run one bounded `dsh headless "<prompt>"` task inside SPARK's project root."""
    if not isinstance(prompt, str) or not (3 <= len(prompt.strip()) <= 4000):
        return {"ok": False, "error": "Prompt must be between 3 and 4000 characters."}
    project_root = Path(__file__).resolve().parents[1]
    workdir = Path(cwd).resolve() if cwd else project_root
    try:
        workdir.relative_to(project_root)
    except ValueError:
        return {"ok": False, "error": "cwd must stay inside the SPARK repository root."}
    if not workdir.is_dir():
        return {"ok": False, "error": "cwd must be an existing directory."}

    exe = find_dsh_binary()
    if runner is None and not exe:
        return {"ok": False, "error": "DeepSeek Harness (dsh) is not installed."}

    cmd = [exe or "dsh", "headless", prompt.strip()]
    if runner is not None:
        code, out, err = runner(cmd, str(workdir), timeout)
    else:
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(workdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            code, out, err = proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            partial = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            return {
                "ok": False,
                "exit_code": 124,
                "cwd": str(workdir),
                "error": f"DeepSeek Harness timed out after {timeout}s.",
                "output": _mask_secrets(partial)[:MAX_HEADLESS_OUTPUT],
            }

    combined = _mask_secrets(((out or "") + ("\n" + err if err else "")).strip())
    if len(combined) > MAX_HEADLESS_OUTPUT:
        combined = combined[:MAX_HEADLESS_OUTPUT] + "\n...[truncated]"
    return {
        "ok": code == 0,
        "exit_code": code,
        "cwd": str(workdir),
        "output": combined,
    }
