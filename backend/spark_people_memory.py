"""Local, project-scoped people notes. Profiles grant no permissions."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import json
from math import sqrt
from uuid import uuid4
from spark_people_recognition import availability, embedding


class PeopleMemory:
    def __init__(self, root):
        self.path = Path(root) / "people-memory.sqlite3"

    @contextmanager
    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("ATTACH DATABASE ? AS biometric", (str(self.path.with_name("people-templates.sqlite3")),))
            db.execute("PRAGMA biometric.secure_delete = ON")
            db.execute("""
                CREATE TABLE IF NOT EXISTS people (
                    project TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL,
                    pronunciation TEXT NOT NULL, relationship TEXT NOT NULL,
                    notes TEXT NOT NULL, PRIMARY KEY (project, id)
                )
            """)
            db.execute("""CREATE TABLE IF NOT EXISTS biometric.templates (
                project TEXT, id TEXT, modality TEXT, model TEXT, vector TEXT,
                PRIMARY KEY(project, id, modality))""")
            db.execute("CREATE TABLE IF NOT EXISTS biometric.paused (project TEXT PRIMARY KEY)")
            yield db

    def list(self, project):
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, name, pronunciation, relationship, notes FROM people "
                "WHERE project = ? ORDER BY name COLLATE NOCASE, id", (project,),
            )
            return [dict(row) for row in rows]

    def save(self, project, profile_id, name, pronunciation, relationship, notes):
        fields = (name, pronunciation, relationship, notes)
        if any(not isinstance(value, str) or len(value) > limit
               for value, limit in zip(fields, (120, 160, 160, 2000))):
            raise ValueError("Enter a short name, pronunciation, relationship and optional notes.")
        name, pronunciation, relationship, notes = (value.strip() for value in fields)
        if not name:
            raise ValueError("Enter a preferred name.")
        if not isinstance(profile_id, str):
            raise ValueError("Invalid people profile.")
        with self._connect() as db:
            if profile_id and profile_id != "owner":
                updated = db.execute(
                    "UPDATE people SET name=?, pronunciation=?, relationship=?, notes=? WHERE project=? AND id=?",
                    (name, pronunciation, relationship, notes, project, profile_id),
                )
                if not updated.rowcount:
                    raise ValueError("People profile was not found in this project.")
            else:
                profile_id = profile_id or uuid4().hex
                db.execute(
                    "INSERT INTO people VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT (project, id) DO UPDATE SET name=excluded.name, "
                    "pronunciation=excluded.pronunciation, relationship=excluded.relationship, notes=excluded.notes",
                    (project, profile_id, name, pronunciation, relationship, notes),
                )
        return {"id": profile_id, "name": name, "pronunciation": pronunciation,
                "relationship": relationship, "notes": notes}

    def delete(self, project, profile_id):
        if not isinstance(profile_id, str) or not profile_id:
            raise ValueError("Select a people profile to delete.")
        with self._connect() as db:
            db.execute("PRAGMA secure_delete = ON")
            deleted = db.execute("DELETE FROM people WHERE project=? AND id=?", (project, profile_id))
            db.execute("DELETE FROM biometric.templates WHERE project=? AND id=?", (project, profile_id))
            return {"id": profile_id, "deleted": bool(deleted.rowcount)}

    def status(self, project):
        with self._connect() as db:
            rows = db.execute("SELECT id, modality FROM biometric.templates WHERE project=?", (project,))
            return {"models": availability(), "enrollments": [dict(row) for row in rows],
                    "paused": bool(db.execute("SELECT 1 FROM biometric.paused WHERE project=?", (project,)).fetchone())}

    def pause(self, project, paused):
        if type(paused) is not bool:
            raise ValueError("Choose whether to pause recognition.")
        with self._connect() as db:
            if paused:
                db.execute("INSERT OR IGNORE INTO biometric.paused VALUES (?)", (project,))
            else:
                db.execute("DELETE FROM biometric.paused WHERE project=?", (project,))
        return self.status(project)

    def enroll(self, project, profile_id, modality, samples, consent):
        if consent is not True:
            raise ValueError("The person being enrolled must explicitly consent to this capture.")
        if modality not in ("face", "voice") or not isinstance(samples, list) or len(samples) != 3:
            raise ValueError("Capture three samples of one modality.")
        if any(not isinstance(sample, bytes) for sample in samples) or len(set(samples)) != 3:
            raise ValueError("Take three distinct captures.")
        version, first = embedding(modality, samples[0])
        total = first.copy()
        for sample in samples[1:]:
            other_version, other = embedding(modality, sample)
            if other_version != version or len(first) != len(other) or sum(a*b for a, b in zip(first, other)) < 0.55:
                raise ValueError("Samples do not match consistently. Retake the enrollment.")
            total = [a+b for a, b in zip(total, other)]
        magnitude = sqrt(sum(value*value for value in total))
        template = [value/magnitude for value in total]
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM people WHERE project=? AND id=?", (project, profile_id)).fetchone():
                raise ValueError("Save a profile before enrollment.")
            db.execute("INSERT OR REPLACE INTO biometric.templates VALUES (?, ?, ?, ?, ?)",
                       (project, profile_id, modality, version, json.dumps(template)))
        return self.status(project)

    def remove_enrollment(self, project, profile_id, modality, approved):
        if approved is not True or modality not in ("face", "voice"):
            raise ValueError("Confirm which enrollment to delete.")
        with self._connect() as db:
            db.execute("DELETE FROM biometric.templates WHERE project=? AND id=? AND modality=?",
                       (project, profile_id, modality))
        return self.status(project)

    def recognize(self, project, samples):
        if not isinstance(samples, dict) or not samples or set(samples) - {"face", "voice"}:
            raise ValueError("Capture a face or a voice sample.")
        unknown = {"name": "Unknown person", "needs_confirmation": True}
        if self.status(project)["paused"]:
            return {**unknown, "reason": "Recognition paused"}
        signals = {}
        for modality, sample in samples.items():
            try:
                signals[modality] = embedding(modality, sample)
            except ValueError:
                return {**unknown, "reason": f"The {modality} sample could not be qualified"}
        with self._connect() as db:
            if db.execute("SELECT 1 FROM biometric.paused WHERE project=?", (project,)).fetchone():
                return {**unknown, "reason": "Recognition paused"}
            matches = set()
            for modality, (model, vector) in signals.items():
                rows = db.execute("SELECT id, vector FROM biometric.templates WHERE project=? AND modality=? AND model=?",
                                  (project, modality, model))
                ranked = []
                for row in rows:
                    stored = json.loads(row["vector"])
                    if len(stored) == len(vector):
                        ranked.append((sum(a*b for a, b in zip(stored, vector)), row["id"]))
                ranked.sort(reverse=True)
                threshold = 0.58 if modality == "face" else 0.78
                if not ranked or ranked[0][0] < threshold or (len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.10):
                    return {**unknown, "reason": f"The {modality} match was uncertain"}
                matches.add(ranked[0][1])
            if len(matches) != 1:
                return {**unknown, "reason": "Face and voice matches disagree"}
            row = db.execute("SELECT id, name, pronunciation, relationship, notes FROM people WHERE project=? AND id=?",
                             (project, matches.pop())).fetchone()
            return {**dict(row), "needs_confirmation": False} if row else unknown
