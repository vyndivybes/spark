
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))

from spark_personal_presenter import Presenter
from spark_cli_execution import recognize

URL = "https://example.com/"

class Chrome:
    def __init__(self):
        self.keys = []
        self.ids = {7}

    async def start(self):
        pass

    async def inventory(self, url):
        return self.ids.copy()

    async def press(self, page_id, key="PageDown"):
        assert page_id == 7
        self.keys.append(key)

    async def close(self):
        pass

def lease():
    return URL, time.monotonic() + 30

def test_natural_commands():
    expected = {
        "scroll up": "up",
        "go up": "up",
        "scroll down": "down",
        "go to the top": "top",
        "go to the bottom": "bottom",
        "hold": "pause",
        "hold here": "pause",
        "smoothly scroll": "smooth",
        "slowly scroll": "smooth",
        "keep scrolling": "resume",
        "stop scrolling": "stop"
    }

    for phrase, action in expected.items():
        assert recognize(phrase) == "presenter:" + action

def test_unapproved_command():
    assert recognize("delete browser history") is None

def test_direction_and_jumps():
    async def run():
        chrome = Chrome()
        p = Presenter(lambda: chrome, lease)

        async def command(action):
            return await p.command("owner", action, lambda: True)

        try:
            assert (await command("start"))["ok"]

            assert (await command("up"))["ok"]
            await asyncio.sleep(2)
            assert "ArrowUp" in chrome.keys

            assert (await command("top"))["ok"]
            assert chrome.keys[-1] == "Control+Home"
            assert p.paused

            assert (await command("bottom"))["ok"]
            assert chrome.keys[-1] == "Control+End"
            assert p.paused

            assert (await command("down"))["ok"]
            await asyncio.sleep(2)
            assert chrome.keys[-1] == "ArrowDown"

            assert (await command("smooth"))["ok"]
            assert p.speed == 0

            assert (await command("pause"))["ok"]
            count = len(chrome.keys)
            await asyncio.sleep(0.8)
            assert len(chrome.keys) == count

        finally:
            await p.stop("owner")

    asyncio.run(run())

def test_no_unauthorized_jump():
    async def run():
        chrome = Chrome()
        p = Presenter(lambda: chrome, lease)

        try:
            assert (await p.command(
                "owner", "start", lambda: True
            ))["ok"]

            assert not (await p.command(
                "other", "top", lambda: True
            ))["ok"]

            assert "Control+Home" not in chrome.keys

        finally:
            await p.stop("owner")

    asyncio.run(run())
