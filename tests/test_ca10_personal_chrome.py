
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

from spark_cli_execution import recognize, execute

def test_recognition():
    assert recognize(
        "Count my personal Chrome tabs."
    ) == "personal_chrome_count"

def test_default_denied(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    monkeypatch.setattr(
        chrome, "permit_path",
        lambda: tmp_path / "permit"
    )

    assert not execute("personal_chrome_count")["ok"]

def test_single_use(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    permit = tmp_path / "permit"
    permit.touch()

    monkeypatch.setattr(
        chrome, "permit_path", lambda: permit
    )

    async def read():
        return 8

    monkeypatch.setattr(chrome, "read_count", read)

    first = execute("personal_chrome_count")
    second = execute("personal_chrome_count")

    assert first["ok"]
    assert "8" in first["text"]
    assert not second["ok"]
    assert not permit.exists()

def test_expired_permit(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    permit = tmp_path / "permit"
    permit.touch()

    old = time.time() - 600
    os.utime(permit, (old, old))

    monkeypatch.setattr(
        chrome, "permit_path", lambda: permit
    )

    assert not execute("personal_chrome_count")["ok"]

def test_failure_is_safe(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    permit = tmp_path / "permit"
    permit.touch()

    monkeypatch.setattr(
        chrome, "permit_path", lambda: permit
    )

    async def read():
        raise RuntimeError("private browser data")

    monkeypatch.setattr(chrome, "read_count", read)

    result = execute("personal_chrome_count")

    assert not result["ok"]
    assert "private browser data" not in str(result)
    assert not permit.exists()

def test_fresh_permit_uses_matching_integer_timestamps(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    permit = tmp_path / "permit"
    permit.touch()
    modified_ns = permit.stat().st_mtime_ns
    modified_seconds = permit.stat().st_mtime
    monkeypatch.setattr(chrome, "permit_path", lambda: permit)
    monkeypatch.setattr(chrome.time, "time_ns", lambda: modified_ns)
    monkeypatch.setattr(chrome.time, "time", lambda: modified_seconds - 0.000001)

    assert chrome.consume_permit()
    assert not chrome.consume_permit()


def test_future_permit_is_denied(monkeypatch, tmp_path):
    import spark_personal_chrome as chrome

    permit = tmp_path / "permit"
    permit.touch()
    future = time.time() + 60
    os.utime(permit, (future, future))
    monkeypatch.setattr(chrome, "permit_path", lambda: permit)

    assert not chrome.consume_permit()
    assert not permit.exists()
