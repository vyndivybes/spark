import sqlite3

import spark_cli_execution as cli


def test_cockpit_execution_records_only_verified_local_metadata(tmp_path, monkeypatch):
    def execute(action):
        return {"ok": action == "status", "text": "private output"}

    monkeypatch.setattr(cli, "execute", execute)
    db = tmp_path / "production-execution.sqlite3"

    assert cli.execute_observed("status", db)["ok"]
    assert not cli.execute_observed("approved:show available local ai models", db)["ok"]
    assert not cli.execute_observed("personal_chrome_count", db)["ok"]

    with sqlite3.connect(db) as reader:
        rows = reader.execute(
            "SELECT route, success, engine, provenance, latency_ms "
            "FROM execution_outcomes ORDER BY rowid"
        ).fetchall()
    assert [row[:4] for row in rows] == [
        ("ollama_status", 1, "deterministic", "cockpit_local_cli"),
        ("list_local_models", 0, "deterministic", "cockpit_local_cli"),
    ]
    assert all(row[4] >= 0 for row in rows)
    assert b"private output" not in db.read_bytes()


def test_journal_failure_preserves_execution_result(tmp_path, monkeypatch):
    reply = {"ok": True, "text": "Ollama is running."}
    monkeypatch.setattr(cli, "execute", lambda action: reply)
    assert cli.execute_observed("status", tmp_path) is reply
