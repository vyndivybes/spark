"""Procedural 16-bit 44.1kHz PCM WAV UI sound generator (adapted from Brahma-sol)."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        raw = bytearray()
        for sample in samples:
            clamped = int(max(min(sample * 32767.0, 32767.0), -32767.0))
            raw.extend(struct.pack("<h", clamped))
        wf.writeframes(raw)


def _deploy_whoosh() -> list[float]:
    n = int(SAMPLE_RATE * 0.38)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        norm = t / 0.38
        env = math.sin(norm * math.pi) ** 1.8
        freq = 220.0 + 750.0 * math.sin(norm * math.pi)
        phase = 2.0 * math.pi * freq * t
        tone = 0.55 * math.sin(phase) + 0.25 * math.sin(phase * 1.5) + 0.15 * math.sin(phase * 2.3)
        out.append(tone * env * 0.7)
    return out


def _telemetry_chirp() -> list[float]:
    n = int(SAMPLE_RATE * 0.11)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        if t < 0.045:
            p_t = t / 0.045
            env = (1.0 - p_t) ** 1.5
            f = 2100.0 + 400.0 * p_t
            s = (0.65 * math.sin(2 * math.pi * f * t) + 0.25 * math.sin(4 * math.pi * f * t)) * env
        elif t < 0.055:
            s = 0.0
        else:
            p_t = (t - 0.055) / 0.055
            env = (1.0 - p_t) ** 2.0
            f = 2800.0 + 600.0 * p_t
            s = (0.75 * math.sin(2 * math.pi * f * t) + 0.25 * math.sin(4 * math.pi * f * t)) * env
        out.append(s * 0.65)
    return out


def _mission_complete() -> list[float]:
    n = int(SAMPLE_RATE * 0.95)
    notes = [(0.00, 587.33, 0.40), (0.08, 739.99, 0.35), (0.16, 880.00, 0.30), (0.24, 1174.66, 0.45)]
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        acc = 0.0
        for start_t, f, amp in notes:
            if t >= start_t:
                dt = t - start_t
                acc += amp * (math.sin(2 * math.pi * f * dt) + 0.22 * math.sin(4 * math.pi * f * dt)) * math.exp(-3.8 * dt)
        out.append(acc * 0.55)
    return out


def _listening_start() -> list[float]:
    n = int(SAMPLE_RATE * 0.15)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        p = t / 0.15
        env = math.sin(p * math.pi)
        f = 780.0 + 520.0 * p
        out.append(math.sin(2 * math.pi * f * t) * env * 0.5)
    return out


SOUND_GENERATORS = {
    "deploy_whoosh.wav": _deploy_whoosh,
    "telemetry_chirp.wav": _telemetry_chirp,
    "mission_complete.wav": _mission_complete,
    "listening_start.wav": _listening_start,
}


def ensure_holographic_sounds(target_dir: Path) -> list[Path]:
    """Generate any missing holographic WAV sound assets in target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for filename, generator in SOUND_GENERATORS.items():
        path = target_dir / filename
        if not path.exists():
            _write_wav(path, generator())
            created.append(path)
    return created
