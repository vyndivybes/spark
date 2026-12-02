"""SPARK Investigation, Persistent Project Memory, Cognitive Workflow,
Multimodal/Spatial Context, Read-Only REA Diagnostics, and Approved File Drafting.

All persistence is project-scoped under SPARK's local data directory.
Credentials and sensitive raw captures are rejected/redacted before storage.
File writes require explicit approval and stay strictly within approved project roots.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

_PROJECT_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_ENTRY_KINDS = frozenset({"preference", "decision", "open_issue", "verified_fix", "procedure", "landmark"})
_SECRET_PATTERNS = (
    re.compile(r"(?:sk|pk|ghp|gho|glpat|xoxb|xoxp|AIza)[A-Za-z0-9_\-]{12,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(?:password|passwd|api[_-]?key|secret[_-]?key|access[_-]?token|bearer)\s*[:=]\s*['\"]?[^\s'\"]{8,}"),
    re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]{256,}"),
)


class InvestigatorError(ValueError):
    """Safe, bounded validation or policy error."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _valid_project(project: str) -> str:
    if not isinstance(project, str) or not _PROJECT_RE.fullmatch(project) or len(project) > 60:
        raise InvestigatorError("Use a valid lowercase project identifier (a-z, 0-9, hyphens).")
    return project


def _contains_secret(text: str) -> bool:
    if not isinstance(text, str):
        return False
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS)


def _assert_no_secrets(*values) -> None:
    for value in values:
        if isinstance(value, str) and _contains_secret(value):
            raise InvestigatorError("Credentials, tokens, or raw base64 captures cannot be stored in project memory.")
        if isinstance(value, dict):
            _assert_no_secrets(*value.values())
        elif isinstance(value, (list, tuple)):
            _assert_no_secrets(*value)


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 3. Persistent Project-Scoped Memory & Self-Learning Playbooks
# ---------------------------------------------------------------------------

class ProjectMemoryStore:
    """Project-scoped persistent memory with provenance, verification timestamps,
    review/correction/export/delete, and proposed playbooks from repeated successes."""

    def __init__(self, data_dir: str | Path, *, playbook_threshold: int = 2):
        self.root = Path(data_dir).resolve() / "project-memory"
        self.playbook_threshold = max(2, int(playbook_threshold))

    def _path(self, project: str) -> Path:
        _valid_project(project)
        path = self.root / f"{project}.json"
        if self.root.is_symlink() or path.is_symlink():
            raise InvestigatorError("Symlinked memory paths are not permitted.")
        return path

    def _load(self, project: str) -> dict:
        path = self._path(project)
        if not path.is_file():
            return {"project": project, "entries": [], "workflow_runs": [], "playbooks": []}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data.setdefault("project", project)
            data.setdefault("entries", [])
            data.setdefault("workflow_runs", [])
            data.setdefault("playbooks", [])
            return data
        except Exception as exc:
            raise InvestigatorError(f"Could not read project memory: {exc}") from exc

    def _save(self, project: str, data: dict) -> None:
        _atomic_write_json(self._path(project), data)

    def remember(
        self,
        project: str,
        *,
        kind: str,
        title: str,
        content: str,
        source: str,
        verified_by: str = "spark",
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> dict:
        _valid_project(project)
        if kind not in _ENTRY_KINDS:
            raise InvestigatorError(f"Unsupported memory kind '{kind}'.")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 160:
            raise InvestigatorError("Memory title must be 1-160 characters.")
        if not isinstance(content, str) or not 1 <= len(content.strip()) <= 4000:
            raise InvestigatorError("Memory content must be 1-4000 characters.")
        if not isinstance(source, str) or not 1 <= len(source.strip()) <= 300:
            raise InvestigatorError("Memory source must be 1-300 characters.")
        _assert_no_secrets(title, content, source, tags or [], metadata or {})

        now = _now_iso()
        entry = {
            "id": f"mem_{secrets.token_hex(6)}",
            "project": project,
            "kind": kind,
            "title": title.strip(),
            "content": content.strip(),
            "source": source.strip(),
            "created_at": now,
            "last_verified_at": now,
            "verified_by": str(verified_by or "spark")[:80],
            "tags": [str(t).strip()[:40] for t in (tags or []) if str(t).strip()][:12],
            "metadata": metadata if isinstance(metadata, dict) else {},
        }
        data = self._load(project)
        data["entries"].append(entry)
        self._save(project, data)
        return entry

    def list_entries(self, project: str, *, kind: str | None = None, query: str | None = None) -> list[dict]:
        data = self._load(project)
        entries = list(data["entries"])
        if kind:
            entries = [e for e in entries if e.get("kind") == kind]
        if query and isinstance(query, str) and query.strip():
            needle = query.strip().lower()
            entries = [
                e for e in entries
                if needle in e.get("title", "").lower()
                or needle in e.get("content", "").lower()
                or needle in e.get("source", "").lower()
                or any(needle in t.lower() for t in e.get("tags", []))
            ]
        return entries

    def update_entry(
        self,
        project: str,
        entry_id: str,
        *,
        title: str | None = None,
        content: str | None = None,
        source: str | None = None,
        verified: bool = True,
        verified_by: str = "user",
    ) -> dict:
        data = self._load(project)
        for entry in data["entries"]:
            if entry["id"] == entry_id:
                _assert_no_secrets(title, content, source)
                if title is not None:
                    entry["title"] = title.strip()[:160]
                if content is not None:
                    entry["content"] = content.strip()[:4000]
                if source is not None:
                    entry["source"] = source.strip()[:300]
                if verified:
                    entry["last_verified_at"] = _now_iso()
                    entry["verified_by"] = str(verified_by or "user")[:80]
                self._save(project, data)
                return entry
        raise InvestigatorError(f"Memory entry '{entry_id}' not found.")

    def delete_entry(self, project: str, entry_id: str) -> dict:
        data = self._load(project)
        before = len(data["entries"])
        data["entries"] = [e for e in data["entries"] if e["id"] != entry_id]
        if len(data["entries"]) == before:
            raise InvestigatorError(f"Memory entry '{entry_id}' not found.")
        self._save(project, data)
        return {"deleted": True, "id": entry_id}

    def export_entries(self, project: str, *, fmt: str = "json") -> str:
        data = self._load(project)
        if fmt == "json":
            return json.dumps(
                {"project": project, "exported_at": _now_iso(), "entries": data["entries"], "playbooks": data["playbooks"]},
                indent=2,
                ensure_ascii=False,
            )
        if fmt == "markdown":
            lines = [f"# SPARK Project Memory — {project}", f"_Exported: {_now_iso()}_", ""]
            for e in data["entries"]:
                lines.append(f"## [{e['kind']}] {e['title']}")
                lines.append(f"- **ID**: `{e['id']}`")
                lines.append(f"- **Source**: {e['source']}")
                lines.append(f"- **Last verified**: {e['last_verified_at']} ({e['verified_by']})")
                lines.append("")
                lines.append(e["content"])
                lines.append("")
            return "\n".join(lines).strip() + "\n"
        raise InvestigatorError("Export format must be 'json' or 'markdown'.")

    def record_workflow_run(
        self,
        project: str,
        *,
        workflow_key: str,
        title: str,
        steps: list[str],
        succeeded: bool,
        evidence: str = "",
    ) -> dict:
        _valid_project(project)
        if not isinstance(workflow_key, str) or not 2 <= len(workflow_key.strip()) <= 80:
            raise InvestigatorError("workflow_key must be 2-80 characters.")
        if not isinstance(steps, list) or not steps:
            raise InvestigatorError("Provide at least one workflow step.")
        _assert_no_secrets(workflow_key, title, steps, evidence)

        data = self._load(project)
        run = {
            "id": f"run_{secrets.token_hex(5)}",
            "workflow_key": workflow_key.strip(),
            "title": title.strip()[:160],
            "steps": [str(s).strip()[:240] for s in steps[:20]],
            "succeeded": bool(succeeded),
            "evidence": str(evidence or "").strip()[:500],
            "recorded_at": _now_iso(),
        }
        data["workflow_runs"].append(run)
        data["workflow_runs"] = data["workflow_runs"][-100:]

        proposed = None
        if succeeded:
            successes = [r for r in data["workflow_runs"] if r["workflow_key"] == run["workflow_key"] and r["succeeded"]]
            existing = next((p for p in data["playbooks"] if p["workflow_key"] == run["workflow_key"]), None)
            if len(successes) >= self.playbook_threshold and existing is None:
                proposed = {
                    "id": f"pb_{secrets.token_hex(5)}",
                    "workflow_key": run["workflow_key"],
                    "title": run["title"],
                    "steps": run["steps"],
                    "status": "proposed",
                    "success_count": len(successes),
                    "proposed_at": _now_iso(),
                    "adopted_at": None,
                }
                data["playbooks"].append(proposed)
            elif existing is not None:
                existing["success_count"] = len(successes)

        self._save(project, data)
        return {"run": run, "proposed_playbook": proposed}

    def list_playbooks(self, project: str, *, status: str | None = None) -> list[dict]:
        data = self._load(project)
        playbooks = list(data["playbooks"])
        if status:
            playbooks = [p for p in playbooks if p.get("status") == status]
        return playbooks

    def review_playbook(self, project: str, playbook_id: str, *, adopt: bool) -> dict:
        data = self._load(project)
        for pb in data["playbooks"]:
            if pb["id"] == playbook_id:
                pb["status"] = "adopted" if adopt else "rejected"
                pb["adopted_at"] = _now_iso() if adopt else None
                if adopt:
                    data["entries"].append({
                        "id": f"mem_{secrets.token_hex(6)}",
                        "project": project,
                        "kind": "procedure",
                        "title": f"Playbook: {pb['title']}",
                        "content": "\n".join(f"{i+1}. {step}" for i, step in enumerate(pb["steps"])),
                        "source": f"playbook:{pb['id']} ({pb['success_count']} successful runs)",
                        "created_at": _now_iso(),
                        "last_verified_at": _now_iso(),
                        "verified_by": "user",
                        "tags": ["playbook", pb["workflow_key"]],
                        "metadata": {"playbook_id": pb["id"]},
                    })
                self._save(project, data)
                return pb
        raise InvestigatorError(f"Playbook '{playbook_id}' not found.")


# ---------------------------------------------------------------------------
# 4. Cognitive Workflow & 5. Multimodal / Spatial Context
# ---------------------------------------------------------------------------

class CognitiveTaskTracker:
    """Resumable cognitive workflow tracker with multimodal artifacts and UI landmarks."""

    def __init__(self, data_dir: str | Path):
        self.root = Path(data_dir).resolve() / "cognitive-tasks"

    def _task_path(self, project: str, task_id: str) -> Path:
        _valid_project(project)
        if not isinstance(task_id, str) or not re.fullmatch(r"[a-zA-Z0-9_\-]{3,64}", task_id):
            raise InvestigatorError("Invalid task_id.")
        folder = self.root / project
        path = folder / f"{task_id}.json"
        if self.root.is_symlink() or folder.is_symlink() or path.is_symlink():
            raise InvestigatorError("Symlinked task paths are not permitted.")
        return path

    def start_task(self, project: str, *, goal: str, task_id: str | None = None, plan_steps: list[str] | None = None) -> dict:
        _valid_project(project)
        if not isinstance(goal, str) or not 3 <= len(goal.strip()) <= 500:
            raise InvestigatorError("Task goal must be 3-500 characters.")
        _assert_no_secrets(goal, plan_steps or [])
        tid = task_id or f"task_{secrets.token_hex(5)}"
        now = _now_iso()
        steps = [str(s).strip()[:200] for s in (plan_steps or ["Gather observable evidence", "Compare likely causes", "Select and run verification check"])]
        state = {
            "task_id": tid,
            "project": project,
            "goal": goal.strip(),
            "status": "investigating",
            "created_at": now,
            "updated_at": now,
            "evidence": [],
            "assumptions": [],
            "hypotheses": [],
            "selected_check": None,
            "plan_steps": steps,
            "revisions": [],
            "next_action": steps[0] if steps else "Gather evidence",
            "blocker": None,
            "context_items": [],
            "landmarks": [],
        }
        _atomic_write_json(self._task_path(project, tid), state)
        return state

    def load_task(self, project: str, task_id: str) -> dict:
        path = self._task_path(project, task_id)
        if not path.is_file():
            raise InvestigatorError(f"Task '{task_id}' not found.")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_task(self, state: dict) -> dict:
        state["updated_at"] = _now_iso()
        _atomic_write_json(self._task_path(state["project"], state["task_id"]), state)
        return state

    def add_evidence(self, project: str, task_id: str, *, kind: str, summary: str, source: str, ref: str = "") -> dict:
        _assert_no_secrets(summary, source, ref)
        state = self.load_task(project, task_id)
        state["evidence"].append({
            "id": f"ev_{secrets.token_hex(4)}",
            "kind": str(kind or "observation")[:40],
            "summary": str(summary).strip()[:1000],
            "source": str(source).strip()[:300],
            "ref": str(ref or "").strip()[:300],
            "captured_at": _now_iso(),
        })
        return self._save_task(state)

    def add_context_item(self, project: str, task_id: str, *, modality: str, label: str, summary: str, ref: str = "", sha256: str = "") -> dict:
        if modality not in ("screenshot", "text", "log", "file", "voice_transcript"):
            raise InvestigatorError("modality must be screenshot, text, log, file, or voice_transcript.")
        _assert_no_secrets(label, summary, ref)
        state = self.load_task(project, task_id)
        state["context_items"].append({
            "id": f"ctx_{secrets.token_hex(4)}",
            "modality": modality,
            "label": str(label).strip()[:160],
            "summary": str(summary).strip()[:1000],
            "ref": str(ref or "").strip()[:300],
            "sha256": str(sha256 or "")[:64],
            "captured_at": _now_iso(),
        })
        return self._save_task(state)

    def save_landmark(self, project: str, task_id: str, *, label: str, selector: str, url: str, text: str = "", role: str = "", bounds: dict | None = None) -> dict:
        _assert_no_secrets(label, selector, url, text)
        state = self.load_task(project, task_id)
        landmark = {
            "id": f"lm_{secrets.token_hex(4)}",
            "label": str(label).strip()[:120],
            "selector": str(selector).strip()[:200],
            "url": str(url).strip()[:500],
            "text": str(text).strip()[:160],
            "role": str(role).strip()[:40],
            "bounds": bounds if isinstance(bounds, dict) else {},
            "captured_at": _now_iso(),
            "last_revalidated_at": None,
            "valid": True,
        }
        state["landmarks"].append(landmark)
        return self._save_task(state)

    def record_landmark_revalidation(self, project: str, task_id: str, landmark_id: str, result: dict) -> dict:
        state = self.load_task(project, task_id)
        for lm in state["landmarks"]:
            if lm["id"] == landmark_id:
                lm["last_revalidated_at"] = _now_iso()
                lm["valid"] = bool(result.get("valid", False))
                lm["revalidation_reason"] = str(result.get("reason", "unknown"))
                if isinstance(result.get("currentBounds"), dict):
                    lm["current_bounds"] = result["currentBounds"]
                return self._save_task(state)
        raise InvestigatorError(f"Landmark '{landmark_id}' not found.")

    def track_assumption(self, project: str, task_id: str, *, text: str, status: str = "unverified") -> dict:
        if status not in ("unverified", "confirmed", "refuted"):
            raise InvestigatorError("Assumption status must be unverified, confirmed, or refuted.")
        _assert_no_secrets(text)
        state = self.load_task(project, task_id)
        state["assumptions"].append({"text": text.strip()[:300], "status": status, "updated_at": _now_iso()})
        return self._save_task(state)

    def add_hypothesis(self, project: str, task_id: str, *, cause: str, confidence: float = 0.5, supporting: list[str] | None = None) -> dict:
        _assert_no_secrets(cause, supporting or [])
        state = self.load_task(project, task_id)
        state["hypotheses"].append({
            "cause": cause.strip()[:300],
            "confidence": max(0.0, min(1.0, float(confidence))),
            "supporting": [str(s)[:200] for s in (supporting or [])],
        })
        state["hypotheses"].sort(key=lambda h: h["confidence"], reverse=True)
        return self._save_task(state)

    def revise_plan(
        self,
        project: str,
        task_id: str,
        *,
        reason: str,
        plan_steps: list[str] | None = None,
        selected_check: str | None = None,
        next_action: str | None = None,
        blocker: str | None = None,
        status: str | None = None,
    ) -> dict:
        _assert_no_secrets(reason, plan_steps or [], selected_check, next_action, blocker)
        state = self.load_task(project, task_id)
        state["revisions"].append({"reason": reason.strip()[:300], "at": _now_iso()})
        if plan_steps is not None:
            state["plan_steps"] = [str(s).strip()[:200] for s in plan_steps]
        if selected_check is not None:
            state["selected_check"] = selected_check.strip()[:300]
        if next_action is not None:
            state["next_action"] = next_action.strip()[:240]
        if blocker is not None:
            state["blocker"] = blocker.strip()[:240] or None
        if status is not None:
            if status not in ("investigating", "blocked", "ready", "completed"):
                raise InvestigatorError("Invalid task status.")
            state["status"] = status
        return self._save_task(state)

    def summarize(self, state: dict) -> dict:
        top_hyp = state["hypotheses"][0]["cause"] if state.get("hypotheses") else None
        return {
            "task_id": state["task_id"],
            "goal": state["goal"],
            "status": state["status"],
            "next_action": state.get("next_action"),
            "blocker": state.get("blocker"),
            "evidence_count": len(state.get("evidence", [])),
            "context_count": len(state.get("context_items", [])),
            "landmark_count": len(state.get("landmarks", [])),
            "top_hypothesis": top_hyp,
            "selected_check": state.get("selected_check"),
            "revision_count": len(state.get("revisions", [])),
        }


# ---------------------------------------------------------------------------
# 2. Read-Only REA Diagnostics
# ---------------------------------------------------------------------------

def check_rea_availability() -> dict:
    """Check whether REA MCP tooling is configured/available locally (read-only)."""
    custom_cmd = os.environ.get("SPARK_REA_COMMAND")
    npx_path = shutil.which("npx")
    if custom_cmd:
        resolved = shutil.which(custom_cmd) or (custom_cmd if Path(custom_cmd).is_file() else None)
        return {
            "rea_available": bool(resolved),
            "mode": "custom_command",
            "command": custom_cmd,
            "reason": "Configured via SPARK_REA_COMMAND." if resolved else f"SPARK_REA_COMMAND '{custom_cmd}' not found.",
            "fallback": "local_diagnostics",
        }
    return {
        "rea_available": bool(npx_path),
        "mode": "npx_offline_rea_agents",
        "command": npx_path or "npx",
        "reason": "npx found; REA MCP tools can be discovered via rea_discover." if npx_path else "npx not found on PATH; using SPARK local read-only diagnostics.",
        "fallback": "local_diagnostics",
    }


def inspect_local_artifact(artifact_path: str | Path, authorized_root: str | Path) -> dict:
    """Read-only inspection of an authorized local artifact with observable evidence."""
    root = Path(authorized_root).resolve()
    raw = root / Path(artifact_path)
    if raw.is_symlink():
        raise InvestigatorError("Symlinked artifacts are not permitted.")
    target = raw.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise InvestigatorError("Artifact must be inside the authorized project root.") from exc
    if not target.is_file():
        raise InvestigatorError(f"Artifact not found: {target.name}")
    if target.stat().st_size > 2_000_000:
        raise InvestigatorError("Artifact exceeds 2 MB read-only inspection limit.")

    rea_status = check_rea_availability()
    text = target.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    findings = []

    error_re = re.compile(r"\b(ERROR|CRITICAL|Exception|Traceback|TypeError|ReferenceError|SyntaxError|FAILED|TimeoutError)\b")
    for idx, line in enumerate(lines, start=1):
        if error_re.search(line) and len(findings) < 25:
            findings.append({
                "kind": "log_or_runtime_indicator",
                "file": str(target),
                "line": idx,
                "evidence": line.strip()[:240],
            })

    if target.suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                findings.append({
                    "kind": "json_structure",
                    "file": str(target),
                    "line": 1,
                    "evidence": f"Top-level JSON keys: {', '.join(list(parsed.keys())[:12])}",
                })
        except json.JSONDecodeError as exc:
            findings.append({
                "kind": "json_parse_error",
                "file": str(target),
                "line": exc.lineno,
                "evidence": f"JSON parse error at line {exc.lineno}: {exc.msg}",
            })

    return {
        "read_only": True,
        "rea_status": rea_status,
        "file": str(target),
        "bytes": target.stat().st_size,
        "line_count": len(lines),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# 6. Research & Analysis + 7. Draft & Write Files with Approval
# ---------------------------------------------------------------------------

def build_investigation_report(
    *,
    problem: str,
    reproduction_status: str,
    observed_evidence: list[dict],
    hypotheses: list[dict],
    proposed_fix: str,
    verification_steps: list[str],
    sources: list[str] | None = None,
    title: str | None = None,
) -> dict:
    """Build a structured investigation report separating observed findings from hypotheses."""
    heading = title or f"Investigation Report: {problem[:80]}"
    md = [
        f"# {heading}",
        "",
        f"**Generated**: {_now_iso()}",
        f"**Reproduction Status**: {reproduction_status}",
        "",
        "## Problem",
        problem.strip(),
        "",
        "## Observed Findings (Evidence)",
    ]
    if observed_evidence:
        for item in observed_evidence:
            src = item.get("source") or item.get("file") or "local"
            summary = item.get("summary") or item.get("evidence") or str(item)
            md.append(f"- **[{src}]** {summary}")
    else:
        md.append("- No direct observations recorded yet.")

    md.extend(["", "## Likely Causes (Hypotheses)"])
    if hypotheses:
        for hyp in hypotheses:
            conf = hyp.get("confidence")
            conf_str = f" (confidence: {int(round(conf * 100))}%)" if isinstance(conf, (int, float)) else ""
            md.append(f"- {hyp.get('cause', str(hyp))}{conf_str}")
    else:
        md.append("- No hypotheses ranked yet.")

    md.extend(["", "## Proposed Fix", proposed_fix.strip() or "Pending further evidence.", "", "## Verification Steps"])
    for idx, step in enumerate(verification_steps or ["Re-run reproduction check"], start=1):
        md.append(f"{idx}. {step}")

    if sources:
        md.extend(["", "## Sources"])
        for src in sources:
            md.append(f"- {src}")

    markdown = "\n".join(md).strip() + "\n"
    return {
        "title": heading,
        "problem": problem,
        "reproduction_status": reproduction_status,
        "observed_evidence": observed_evidence,
        "hypotheses": hypotheses,
        "proposed_fix": proposed_fix,
        "verification_steps": verification_steps,
        "sources": sources or [],
        "markdown": markdown,
    }


class ApprovedFileDrafter:
    """Drafts Markdown reports, runbooks, and project files with preview/diff,
    explicit approval, approved-folder enforcement, and existing-file preservation."""

    def __init__(self, approved_roots: list[str | Path]):
        self.approved_roots = [Path(r).resolve() for r in approved_roots if r]
        self._drafts: dict[str, dict] = {}

    def _resolve_approved(self, target_path: str | Path) -> Path:
        raw = Path(target_path)
        if raw.is_symlink():
            raise InvestigatorError("Symlinked target files are not permitted.")
        resolved = raw.resolve()
        for root in self.approved_roots:
            try:
                resolved.relative_to(root)
                return resolved
            except ValueError:
                continue
        raise InvestigatorError("Target path is outside approved project folders.")

    def create_draft(self, target_path: str | Path, content: str, *, preserve_existing: bool = True, project: str = "default") -> dict:
        if not isinstance(content, str) or not content.strip():
            raise InvestigatorError("Draft content must be non-empty text.")
        resolved = self._resolve_approved(target_path)
        existed = resolved.is_file()
        existing_text = resolved.read_text(encoding="utf-8", errors="replace") if existed else ""
        diff_lines = list(
            difflib.unified_diff(
                existing_text.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile=f"a/{resolved.name}" if existed else "/dev/null",
                tofile=f"b/{resolved.name}",
                n=2,
            )
        )
        draft_id = f"draft_{secrets.token_hex(6)}"
        draft = {
            "draft_id": draft_id,
            "project": project,
            "target_path": str(resolved),
            "existed": existed,
            "preserve_existing": bool(preserve_existing),
            "content": content,
            "preview": content[:1200],
            "diff": "".join(diff_lines)[:4000],
            "created_at": _now_iso(),
            "saved": False,
        }
        self._drafts[draft_id] = draft
        return {k: v for k, v in draft.items() if k != "content"}

    def approve_and_save(self, draft_id: str, *, approved: bool, project: str = "default") -> dict:
        draft = self._drafts.get(draft_id)
        if not draft or draft["project"] != project:
            raise InvestigatorError(f"Draft '{draft_id}' not found.")
        if not approved:
            self._drafts.pop(draft_id, None)
            return {"saved": False, "draft_id": draft_id, "reason": "denied_by_user"}

        target = self._resolve_approved(draft["target_path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        final_path = target
        preserved_path = None
        if target.is_file() and draft["preserve_existing"]:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            candidate = target.with_name(f"{target.stem}-{stamp}{target.suffix}")
            counter = 1
            while candidate.exists():
                candidate = target.with_name(f"{target.stem}-{stamp}-{counter}{target.suffix}")
                counter += 1
            preserved_path = str(target)
            final_path = candidate

        tmp = final_path.with_name(f".{final_path.name}.{secrets.token_hex(4)}.tmp")
        try:
            tmp.write_text(draft["content"], encoding="utf-8")
            os.replace(tmp, final_path)
        finally:
            tmp.unlink(missing_ok=True)

        draft["saved"] = True
        self._drafts.pop(draft_id, None)
        return {
            "saved": True,
            "draft_id": draft_id,
            "final_path": str(final_path),
            "preserved_existing_path": preserved_path,
        }
