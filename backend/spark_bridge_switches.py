"""Persistent governed connectivity and kill-switch toggles for SPARK bridges."""

from __future__ import annotations

import json
import os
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

SERVICE_TO_BRIDGE = {
    **{k: k for k in DEFAULT_BRIDGES},
    "vaos-jarvis": "vaos",
    "vyndi-os": "vyndi_os",
    "whatsapp_bridge": "whatsapp",
    "google-drive": "gdrive",
    "obsidian-vault": "obsidian",
    "llm-wiki": "llm_wiki",
    "holo": "holo_files",
    "brain": "brain_graph",
}


def default_bridge_switches_path(root: Path | str | None = None) -> Path:
    """Resolve the canonical bridge-switches.json path for workspace or test stores."""
    if root is not None:
        return Path(root) / "bridge-switches.json"
    explicit = os.environ.get("SPARK_BRIDGE_SWITCHES_PATH")
    if explicit:
        return Path(explicit)
    workspace_root = Path(
        os.environ.get("SPARK_WORKSPACE_DATA_ROOT")
        or (Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".spark") / "SPARK" / "workspace")
    )
    return workspace_root / "bridge-switches.json"


class BridgeSwitchStore:
    """Thread-safe persistent kill-switch store and runtime enforcer for SPARK bridges."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_bridge_switches_path()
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

    @staticmethod
    def resolve_bridge_id(service_or_bridge: str | None) -> str | None:
        if not isinstance(service_or_bridge, str):
            return None
        return SERVICE_TO_BRIDGE.get(service_or_bridge.strip().lower())

    def is_enabled(self, service_or_bridge: str | None) -> bool:
        bridge_id = self.resolve_bridge_id(service_or_bridge)
        if bridge_id is None:
            return True
        with self._lock:
            return bool(self._load()[bridge_id]["enabled"])

    def require_enabled(self, service_or_bridge: str | None, error_cls: type[Exception] = ValueError) -> None:
        bridge_id = self.resolve_bridge_id(service_or_bridge)
        if bridge_id is None:
            return
        with self._lock:
            state = self._load()
            entry = state[bridge_id]
            if not entry.get("enabled", True):
                raise error_cls(f"{entry['label']} is disabled by its bridge kill switch.")

    def set_enabled(self, bridge_id: str, enabled: bool) -> dict:
        if bridge_id not in DEFAULT_BRIDGES:
            return {"ok": False, "error": f"Unknown bridge: {bridge_id}"}
        with self._lock:
            state = self._load()
            state[bridge_id]["enabled"] = bool(enabled)
            state[bridge_id]["updated"] = time.time()
            self._save(state)
            return {"ok": True, "id": bridge_id, "enabled": bool(enabled), "bridges": state}
