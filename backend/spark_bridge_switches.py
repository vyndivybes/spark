"""Persistent governed connectivity and kill-switch toggles for SPARK bridges."""

from __future__ import annotations

import json
from pathlib import Path
import threading
import time

DEFAULT_BRIDGES = {
    "vaos": {"label": "VAOS", "group": "enterprise", "enabled": True, "mode": "read_only_governed"},
    "vyndi_os": {"label": "VYNDI OS", "group": "enterprise", "enabled": True, "mode": "read_only_no_camera"},
    "vedm": {"label": "VEDM", "group": "enterprise", "enabled": True, "mode": "read_only_governed"},
    "whatsapp": {"label": "WhatsApp", "group": "comms", "enabled": True, "mode": "approval_gated"},
    "telegram": {"label": "Telegram", "group": "comms", "enabled": True, "mode": "approval_gated"},
    "signal": {"label": "Signal", "group": "comms", "enabled": True, "mode": "approval_gated"},
    "gmail": {"label": "Gmail", "group": "google", "enabled": True, "mode": "read_and_draft"},
    "gdrive": {"label": "Google Drive", "group": "google", "enabled": True, "mode": "read_only"},
    "graphiti": {"label": "Graphiti", "group": "knowledge", "enabled": True, "mode": "temporal_memory"},
    "graphify": {"label": "Graphify", "group": "knowledge", "enabled": True, "mode": "code_graph"},
    "obsidian": {"label": "Obsidian", "group": "knowledge", "enabled": True, "mode": "local_vault"},
    "langgraph": {"label": "LangGraph", "group": "knowledge", "enabled": True, "mode": "agent_workflow"},
    "llm_wiki": {"label": "LLM-Wiki", "group": "knowledge", "enabled": True, "mode": "structured_wiki"},
    "holo_files": {"label": "Holo PC Files", "group": "spatial", "enabled": True, "mode": "gesture_controlled"},
    "brain_graph": {"label": "Brain Graph", "group": "spatial", "enabled": True, "mode": "live_schema"},
    "pc_optimization": {"label": "PC Optimization", "group": "system", "enabled": True, "mode": "resource_guard"},
    "autonomy": {"label": "Autonomy", "group": "system", "enabled": True, "mode": "approval_gated"},
}


class BridgeSwitchStore:
    """Thread-safe persistent kill-switch store for SPARK bridges."""

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load(self) -> dict:
        state = {k: dict(v) for k, v in DEFAULT_BRIDGES.items()}
        if self.path.is_file():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for key, val in saved.items():
                        if key in state and isinstance(val, dict) and isinstance(val.get("enabled"), bool):
                            state[key]["enabled"] = val["enabled"]
                            if "updated" in val:
                                state[key]["updated"] = val["updated"]
            except Exception:
                pass
        return state

    def _save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def status(self) -> dict:
        with self._lock:
            return {"ok": True, "bridges": self._load()}

    def set_enabled(self, bridge_id: str, enabled: bool) -> dict:
        if bridge_id not in DEFAULT_BRIDGES:
            return {"ok": False, "error": f"Unknown bridge: {bridge_id}"}
        with self._lock:
            state = self._load()
            state[bridge_id]["enabled"] = bool(enabled)
            state[bridge_id]["updated"] = time.time()
            self._save(state)
            return {"ok": True, "id": bridge_id, "enabled": bool(enabled), "bridges": state}
