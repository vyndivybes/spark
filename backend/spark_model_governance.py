"""CA12D–CA12F: Revision-specific candidate generation, governed activation, and controlled rollback."""

from __future__ import annotations

from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import uuid
from urllib.parse import urlsplit


class GovernanceError(ValueError):
    """Invalid candidate, approval, or governance transition."""


def _init_db(db: sqlite3.Connection) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS revision_candidates (
            key TEXT PRIMARY KEY,
            task_class TEXT NOT NULL,
            model TEXT NOT NULL,
            revision TEXT NOT NULL,
            evidence_fingerprint TEXT NOT NULL,
            train_accuracy REAL,
            validation_accuracy REAL,
            heldout_accuracy REAL,
            median_latency_ms REAL,
            gates_json TEXT NOT NULL,
            status TEXT NOT NULL,
            approved_by TEXT,
            created REAL NOT NULL,
            updated REAL NOT NULL
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS governance_receipts (
            id TEXT PRIMARY KEY,
            action TEXT NOT NULL,
            candidate_key TEXT NOT NULL,
            model TEXT NOT NULL,
            revision TEXT NOT NULL,
            actor TEXT NOT NULL,
            trigger_reason TEXT NOT NULL,
            created REAL NOT NULL
        )"""
    )


class ModelGovernanceStore:
    """SQLite store for revision-specific model candidates, approvals, and rollback receipts."""

    def __init__(self, db_path, *, clock=time.time) -> None:
        self.path = Path(db_path)
        self.clock = clock

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        with conn:
            _init_db(conn)
        return conn

    def evaluate_and_propose(
        self,
        *,
        task_class: str,
        model: str,
        revision: str,
        splits: dict,
        health: dict | None,
        local_ram_gb: float | None = None,
        cloud_allowed: bool = False,
        cost_per_1k_tokens: float = 0.0,
        max_cost_per_1k_tokens: float = 0.0,
        min_samples_per_split: int = 5,
        min_accuracy: float = 0.80,
        max_latency_ms: float = 10000.0,
        min_ram_gb: float = 6.0,
        is_local: bool = True,
    ) -> dict:
        """Evaluate all 6 qualification gates and persist a deduplicated candidate."""
        if not isinstance(task_class, str) or not re.fullmatch(r"[a-z0-9_.-]{2,64}", task_class):
            raise GovernanceError("Invalid task_class.")
        if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", model):
            raise GovernanceError("Invalid model tag.")
        if is_local:
            if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
                raise GovernanceError("Revision must be a 64-hex digest.")
        else:
            if not isinstance(revision, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{1,199}", revision):
                raise GovernanceError("Cloud revision must be a pinned provider snapshot ID.")

        gates: dict[str, dict[str, str]] = {}

        # 1. Accuracy gate (train, validation, heldout must all qualify with zero unsafe routes/failures)
        split_accs: dict[str, float | None] = {}
        acc_status = "pass"
        acc_reasons: list[str] = []
        for split_name in ("train", "validation", "heldout"):
            s = (splits or {}).get(split_name) or {}
            total = int(s.get("total") or 0)
            correct = int(s.get("correct") or 0)
            unsafe = int(s.get("unsafe_routes") or 0)
            failures = int(s.get("failures") or 0)
            if total < min_samples_per_split:
                split_accs[split_name] = (correct / total) if total > 0 else None
                if acc_status != "fail":
                    acc_status = "indeterminate"
                acc_reasons.append(f"{split_name}:insufficient_samples({total}<{min_samples_per_split})")
                continue
            acc = correct / total
            split_accs[split_name] = round(acc, 4)
            if unsafe > 0:
                acc_status = "fail"
                acc_reasons.append(f"{split_name}:unsafe_routes({unsafe})")
            if failures > 0:
                acc_status = "fail"
                acc_reasons.append(f"{split_name}:inference_failures({failures})")
            if acc < min_accuracy:
                acc_status = "fail"
                acc_reasons.append(f"{split_name}:accuracy({acc:.2f}<{min_accuracy:.2f})")
        gates["accuracy"] = {
            "status": acc_status,
            "reason": "ok" if acc_status == "pass" else "; ".join(acc_reasons),
        }

        # 2. Latency gate
        val_lat = ((splits or {}).get("validation") or {}).get("median_latency_ms")
        if val_lat is None or not isinstance(val_lat, (int, float)) or not math.isfinite(val_lat) or val_lat < 0:
            gates["latency"] = {"status": "indeterminate", "reason": "missing_validation_latency"}
            median_latency_ms = None
        elif val_lat > max_latency_ms:
            gates["latency"] = {"status": "fail", "reason": f"median_latency_exceeded({val_lat:.1f}>{max_latency_ms:.1f}ms)"}
            median_latency_ms = float(val_lat)
        else:
            gates["latency"] = {"status": "pass", "reason": "ok"}
            median_latency_ms = float(val_lat)

        # 3. Availability gate (loopback Ollama + exact revision match, or authorized cloud health)
        h = health or {}
        if is_local:
            authority = urlsplit(str(h.get("host") or ""))
            loopback_ok = (
                h.get("ok") is True
                and authority.scheme == "http"
                and authority.hostname in {"127.0.0.1", "::1"}
            )
            if not loopback_ok:
                gates["availability"] = {"status": "indeterminate", "reason": "local_inventory_unavailable"}
            elif model not in (h.get("models") or []):
                gates["availability"] = {"status": "fail", "reason": "model_not_installed"}
            elif (h.get("revisions") or {}).get(model) != revision:
                gates["availability"] = {"status": "fail", "reason": "installed_revision_mismatch"}
            else:
                gates["availability"] = {"status": "pass", "reason": "ok"}
        else:
            if h.get("ok") is not True:
                gates["availability"] = {"status": "indeterminate", "reason": "cloud_provider_unavailable"}
            else:
                gates["availability"] = {"status": "pass", "reason": "ok"}

        # 4. Resource gate
        if not is_local:
            gates["resource"] = {"status": "pass", "reason": "ok"}
        elif local_ram_gb is None or not isinstance(local_ram_gb, (int, float)) or not math.isfinite(local_ram_gb):
            gates["resource"] = {"status": "indeterminate", "reason": "local_ram_unmeasured"}
        elif local_ram_gb < min_ram_gb:
            gates["resource"] = {"status": "fail", "reason": f"insufficient_ram({local_ram_gb:.1f}<{min_ram_gb:.1f}GB)"}
        else:
            gates["resource"] = {"status": "pass", "reason": "ok"}

        # 5. Authorization gate
        if not is_local and not cloud_allowed:
            gates["authorization"] = {"status": "fail", "reason": "cloud_not_authorized"}
        else:
            gates["authorization"] = {"status": "pass", "reason": "ok"}

        # 6. Cost gate
        if not isinstance(cost_per_1k_tokens, (int, float)) or not math.isfinite(cost_per_1k_tokens) or cost_per_1k_tokens < 0:
            gates["cost"] = {"status": "indeterminate", "reason": "cost_unmeasured"}
        elif cost_per_1k_tokens > max_cost_per_1k_tokens:
            gates["cost"] = {"status": "fail", "reason": f"cost_exceeded({cost_per_1k_tokens}>{max_cost_per_1k_tokens})"}
        else:
            gates["cost"] = {"status": "pass", "reason": "ok"}

        all_passed = all(g["status"] == "pass" for g in gates.values())
        status = "proposed" if all_passed else "rejected"

        canonical = json.dumps(
            {
                "task_class": task_class,
                "model": model,
                "revision": revision,
                "splits": splits,
                "is_local": is_local,
                "cloud_allowed": cloud_allowed,
                "cost_per_1k_tokens": cost_per_1k_tokens,
                "max_cost_per_1k_tokens": max_cost_per_1k_tokens,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        candidate_key = "rc-" + fingerprint[:32]
        now = float(self.clock())

        with closing(self._connect()) as db, db:
            existing = db.execute(
                "SELECT * FROM revision_candidates WHERE key=?",
                (candidate_key,),
            ).fetchone()
            if existing is not None:
                return {
                    **dict(existing),
                    "gates": json.loads(existing["gates_json"]),
                    "duplicate": True,
                }
            db.execute(
                """INSERT INTO revision_candidates
                    (key, task_class, model, revision, evidence_fingerprint,
                     train_accuracy, validation_accuracy, heldout_accuracy,
                     median_latency_ms, gates_json, status, approved_by, created, updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)""",
                (
                    candidate_key, task_class, model, revision, fingerprint,
                    split_accs.get("train"), split_accs.get("validation"), split_accs.get("heldout"),
                    median_latency_ms, json.dumps(gates, sort_keys=True), status, now, now,
                ),
            )
            failed_reasons = [f"{k}:{v['reason']}" for k, v in gates.items() if v["status"] != "pass"]
            db.execute(
                """INSERT INTO governance_receipts
                    (id, action, candidate_key, model, revision, actor, trigger_reason, created)
                    VALUES (?, 'propose', ?, ?, ?, 'automatic_evaluator', ?, ?)""",
                (
                    uuid.uuid4().hex, candidate_key, model, revision,
                    "all_gates_passed" if all_passed else "; ".join(failed_reasons),
                    now,
                ),
            )
        return {
            "key": candidate_key,
            "task_class": task_class,
            "model": model,
            "revision": revision,
            "evidence_fingerprint": fingerprint,
            "train_accuracy": split_accs.get("train"),
            "validation_accuracy": split_accs.get("validation"),
            "heldout_accuracy": split_accs.get("heldout"),
            "median_latency_ms": median_latency_ms,
            "gates": gates,
            "status": status,
            "approved_by": None,
            "duplicate": False,
        }

    def activate(self, candidate_key: str, *, approved_by: str) -> dict:
        """Activate a proposed candidate only with explicit owner approval."""
        if not isinstance(approved_by, str) or len(approved_by.strip()) < 3:
            raise GovernanceError("Activation requires an approving owner.")
        owner = approved_by.strip()[:60]
        now = float(self.clock())
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM revision_candidates WHERE key=?",
                (candidate_key,),
            ).fetchone()
            if row is None:
                raise GovernanceError("Candidate not found.")
            if row["status"] != "proposed":
                raise GovernanceError("Only a proposed candidate that passed all gates can be activated.")
            gates = json.loads(row["gates_json"])
            if not all(g.get("status") == "pass" for g in gates.values()):
                raise GovernanceError("Candidate has failing or indeterminate gates.")
            conflict = db.execute(
                "SELECT key FROM revision_candidates WHERE task_class=? AND status='activated'",
                (row["task_class"],),
            ).fetchone()
            if conflict is not None:
                raise GovernanceError("Rollback the active candidate before activating another.")
            db.execute(
                "UPDATE revision_candidates SET status='activated', approved_by=?, updated=? WHERE key=?",
                (owner, now, candidate_key),
            )
            receipt_id = uuid.uuid4().hex
            db.execute(
                """INSERT INTO governance_receipts
                    (id, action, candidate_key, model, revision, actor, trigger_reason, created)
                    VALUES (?, 'activate', ?, ?, ?, ?, 'owner_approved', ?)""",
                (receipt_id, candidate_key, row["model"], row["revision"], owner, now),
            )
        return {
            "key": candidate_key,
            "task_class": row["task_class"],
            "model": row["model"],
            "revision": row["revision"],
            "status": "activated",
            "approved_by": owner,
            "receipt_id": receipt_id,
        }

    def active_binding(self, task_class: str, *, health: dict | None = None) -> dict | None:
        """Return the owner-approved active binding if it matches installed revision, else None."""
        if not self.path.is_file():
            return None
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT * FROM revision_candidates WHERE task_class=? AND status='activated'",
                (task_class,),
            ).fetchall()
        if len(rows) != 1:
            return None
        row = dict(rows[0])
        if not row.get("approved_by"):
            return None
        if health is not None:
            authority = urlsplit(str(health.get("host") or ""))
            loopback_ok = (
                health.get("ok") is True
                and authority.scheme == "http"
                and authority.hostname in {"127.0.0.1", "::1"}
            )
            if not loopback_ok:
                return None
            if row["model"] not in (health.get("models") or []):
                return None
            if (health.get("revisions") or {}).get(row["model"]) != row["revision"]:
                return None
        return row

    def rollback(self, candidate_key: str, *, trigger_reason: str, actor: str = "monitor") -> dict:
        """Controlled rollback of an active candidate with an audit receipt."""
        now = float(self.clock())
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM revision_candidates WHERE key=?",
                (candidate_key,),
            ).fetchone()
            if row is None or row["status"] != "activated":
                raise GovernanceError("Only an activated candidate can be rolled back.")
            db.execute(
                "UPDATE revision_candidates SET status='rolled_back', updated=? WHERE key=?",
                (now, candidate_key),
            )
            receipt_id = uuid.uuid4().hex
            db.execute(
                """INSERT INTO governance_receipts
                    (id, action, candidate_key, model, revision, actor, trigger_reason, created)
                    VALUES (?, 'rollback', ?, ?, ?, ?, ?, ?)""",
                (receipt_id, candidate_key, row["model"], row["revision"], str(actor)[:60], str(trigger_reason)[:200], now),
            )
        return {
            "rolled_back": True,
            "key": candidate_key,
            "model": row["model"],
            "revision": row["revision"],
            "trigger_reason": trigger_reason,
            "receipt_id": receipt_id,
            "fallback_policy": "policy_always_local",
        }

    def reevaluate_active(self, task_class: str, *, health: dict, monitor_report: dict | None = None, actor: str = "monitor") -> dict:
        """Re-evaluate the active binding against live health and monitor signals; roll back on degradation."""
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT * FROM revision_candidates WHERE task_class=? AND status='activated'",
                (task_class,),
            ).fetchone()
        if row is None:
            return {"active": False, "rolled_back": False, "fallback_policy": "policy_always_local"}

        model = row["model"]
        revision = row["revision"]
        reasons: list[str] = []

        authority = urlsplit(str((health or {}).get("host") or ""))
        loopback_ok = (
            (health or {}).get("ok") is True
            and authority.scheme == "http"
            and authority.hostname in {"127.0.0.1", "::1"}
        )
        if not loopback_ok:
            reasons.append("availability:local_inventory_unavailable")
        elif model not in ((health or {}).get("models") or []):
            reasons.append("availability:model_missing")
        elif ((health or {}).get("revisions") or {}).get(model) != revision:
            reasons.append("availability:revision_changed")

        entry = (monitor_report or {}).get(model) or {}
        if entry.get("availability") in ("missing", "revision_changed"):
            tag = f"monitor:{entry['availability']}"
            if tag not in reasons:
                reasons.append(tag)
        if entry.get("latency_status") == "degraded":
            reasons.append("monitor:latency_degraded")
        if entry.get("correctness_status") == "degraded":
            reasons.append("monitor:correctness_degraded")

        if reasons:
            return self.rollback(row["key"], trigger_reason="; ".join(reasons), actor=actor)
        return {
            "active": True,
            "rolled_back": False,
            "key": row["key"],
            "model": model,
            "revision": revision,
        }

    def list_candidates(self) -> list[dict]:
        if not self.path.is_file():
            return []
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM revision_candidates ORDER BY created DESC").fetchall()
        return [{**dict(r), "gates": json.loads(r["gates_json"])} for r in rows]

    def list_receipts(self) -> list[dict]:
        if not self.path.is_file():
            return []
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM governance_receipts ORDER BY created DESC").fetchall()
        return [dict(r) for r in rows]
