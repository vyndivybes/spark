
import sys
import time
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

from spark_personal_presenter import Presenter, identify
from spark_cli_execution import recognize

URL = "https://example.com/"

class FakeChrome:
    def __init__(self):
        self.ids = {7}
        self.presses = []
        self.closed = False

    async def start(self):
        pass

    async def inventory(self, url):
        return self.ids.copy()

    async def press(self, page_id, key="ArrowDown"):
        self.presses.append(page_id)

    async def close(self):
        self.closed = True

def lease():
    return URL, time.monotonic() + 30

def test_recognition():
    for phrase, action in [
        ("start presenter", "start"),
        ("pause presenter", "pause"),
        ("resume presenter", "resume"),
        ("stop presenter", "stop"),
        ("scroll faster", "faster"),
        ("scroll slower", "slower")
    ]:
        assert recognize(
            "Spark, " + phrase + "."
        ) == "presenter:" + action

def test_exact_target():
    result = {
        "content": [{
            "type": "text",
            "text": "7: Demo " + URL + " [selected]"
        }]
    }
    assert identify(result, URL) == {7}
    assert not identify(result, URL + "other")

def test_duplicate_target():
    result = {
        "content": [{
            "type": "text",
            "text": f"7: {URL}\n8: {URL}"
        }]
    }
    assert identify(result, URL) == {7, 8}

def test_default_denied():
    async def run():
        p = Presenter(FakeChrome, lambda: None)
        result = await p.command("a", "start", lambda: True)
        assert not result["ok"]
    asyncio.run(run())

def test_owner_pause_resume_stop():
    async def run():
        chrome = FakeChrome()
        p = Presenter(lambda: chrome, lease)

        assert (await p.command("a", "start", lambda: True))["ok"]
        assert not (await p.command("b", "stop", lambda: True))["ok"]
        assert (await p.command("a", "pause", lambda: True))["ok"]

        count = len(chrome.presses)
        await asyncio.sleep(0.3)
        assert len(chrome.presses) == count

        assert (await p.command("a", "faster", lambda: True))["ok"]
        assert (await p.command("a", "resume", lambda: True))["ok"]
        assert (await p.command("a", "stop", lambda: True))["ok"]
        assert chrome.closed

    asyncio.run(run())

def test_authorization_revoked():
    async def run():
        chrome = FakeChrome()
        valid = [True]
        p = Presenter(lambda: chrome, lease)

        assert (await p.command(
            "a", "start", lambda: valid[0]
        ))["ok"]

        valid[0] = False
        await asyncio.wait_for(p.task, 5)
        assert chrome.closed
        assert len(chrome.presses) == 1

    asyncio.run(run())

def test_target_disappears():
    async def run():
        chrome = FakeChrome()
        p = Presenter(lambda: chrome, lease)

        assert (await p.command("a", "start", lambda: True))["ok"]
        chrome.ids.clear()

        await asyncio.wait_for(p.task, 5)

        assert chrome.closed
        assert len(chrome.presses) == 1

    asyncio.run(run())
