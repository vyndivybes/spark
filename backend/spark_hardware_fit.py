"""Hardware auto-detection and local model fit advisor (adapted from OpenJarvis)."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from typing import Any, Optional


def _detect_ram_gb() -> float:
    if sys.platform == "win32":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return round(stat.ullTotalPhys / (1024 ** 3), 2)
    return 0.0


def _detect_gpu_vram_gb() -> tuple[Optional[str], float]:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            first = proc.stdout.strip().splitlines()[0]
            name, mib = [p.strip() for p in first.split(",", 1)]
            return name, round(float(mib) / 1024.0, 2)
    except Exception:
        pass
    return None, 0.0


def detect_hardware_profile() -> dict[str, Any]:
    gpu_name, vram_gb = _detect_gpu_vram_gb()
    return {
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": _detect_ram_gb(),
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
    }


def recommend_local_models(profile: dict[str, Any]) -> list[dict[str, str]]:
    """Recommend local Ollama models sized to detected VRAM/RAM."""
    vram = float(profile.get("vram_gb") or 0.0)
    ram = float(profile.get("ram_gb") or 0.0)
    if vram >= 12.0 or (vram == 0.0 and ram >= 32.0):
        return [
            {"model": "qwen2.5:14b", "tier": "high", "reason": "Fits 12+ GB VRAM / 32+ GB RAM"},
            {"model": "llama3.1:8b", "tier": "fast", "reason": "Low-latency local tool & chat"},
        ]
    if vram >= 6.0 or ram >= 16.0:
        return [
            {"model": "llama3.1:8b", "tier": "balanced", "reason": "Fits 6+ GB VRAM / 16+ GB RAM"},
            {"model": "llama3.2:3b", "tier": "fast", "reason": "Fast local fallback"},
        ]
    return [
        {"model": "llama3.2:3b", "tier": "compact", "reason": "Lightweight 3B footprint"},
        {"model": "qwen2.5:1.5b", "tier": "ultra-light", "reason": "CPU/low-RAM friendly"},
    ]
