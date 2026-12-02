import asyncio
import base64
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from spark_browser_session import BrowserSessions, destination, register_browser_sessions


async def until(predicate, timeout=15):
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0.01)



class PresenterSessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.events = []
        class Socket:
            async def emit(inner, event, data, room=None):
                self.events.append((event, data, room))
        self.page = AsyncMock()
        self.page.is_closed = lambda: False
        self.page.set_default_timeout = lambda value: None
        self.page.url = 'about:blank'
        self.page.screenshot.return_value = b'jpeg'
        self.browser = AsyncMock()
        self.browser.new_page.return_value = self.page
        self.driver = AsyncMock()
        self.launch = AsyncMock(return_value=(self.driver, self.browser))
        self.allowed = True
        self.sessions = BrowserSessions(Socket(), lambda sid: self.allowed, self.launch, interval=0.01)


    async def asyncTearDown(self):
        await self.sessions.close()


    async def start(self, sid='one', session_id='view'):
        await self.sessions.start(sid, {'session_id': session_id})
        await until(lambda: any(e[0] == 'web_browser_frame' and e[2] == sid for e in self.events))


    async def test_presentation_scroll_controls_and_validation(self):
        await self.sessions._apply(self.page, {'action': 'present_scroll', 'direction': 'down', 'speed': 'slow'})
        self.page.evaluate.assert_awaited_once()
        self.assertIn('requestAnimationFrame', self.page.evaluate.await_args.args[0])
        self.assertEqual(self.page.evaluate.await_args.args[1], {'direction': 'down', 'speed': 120})
        for action in ('pause_scroll', 'resume_scroll', 'stop_scroll', 'speed_up', 'slow_down', 'zoom_in', 'zoom_out'):
            await self.sessions._apply(self.page, {'action': action})
        self.assertEqual(self.page.evaluate.await_count, 8)
        for payload in (
            {'action': 'present_scroll', 'direction': 'sideways'},
            {'action': 'present_scroll', 'direction': 'up', 'speed': 'extreme'},
            {'action': 'present_scroll', 'direction': 'down', 'speed': 300000},
        ):
            with self.assertRaises(ValueError):
                await self.sessions._apply(self.page, payload)
        self.assertEqual(self.page.evaluate.await_count, 8)


    async def test_presentation_commands_remain_owned_by_one_session(self):
        await self.start()
        await self.sessions.command('other', {'session_id': 'view', 'action': 'present_scroll', 'direction': 'down'})
        await self.sessions.command('one', {'session_id': 'old', 'action': 'present_scroll', 'direction': 'down'})
        await asyncio.sleep(0.03)
        self.page.evaluate.assert_not_awaited()
        await self.sessions.command('one', {'session_id': 'view', 'action': 'present_scroll', 'direction': 'down'})
        await until(lambda: self.page.evaluate.await_count == 1)
        await self.sessions.command('one', {'session_id': 'view', 'action': 'stop_scroll'})
        await until(lambda: self.page.evaluate.await_count == 2)



class PresenterChromiumTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_chromium_presentation_scroll_pause_resume_stop(self):
        """Exercise actual Chromium animation, not just mocked evaluate calls."""
        from playwright.async_api import async_playwright
        class NoopSocket:
            async def emit(self, *args, **kwargs):
                pass
        controller = BrowserSessions(NoopSocket(), lambda sid: True)
        async with async_playwright() as driver:
            browser = await driver.chromium.launch(headless=True)
            try:
                page = await browser.new_page(viewport={"width": 1440, "height": 900})
                await page.set_content('<html><body style="margin:0"><main style="height:7000px">SPARK SCROLL TEST</main></body></html>')
                await controller._apply(page, {"action": "present_scroll", "direction": "down", "speed": "slow"})
                await page.wait_for_function("window.scrollY > 35", timeout=5000)
                await controller._apply(page, {"action": "pause_scroll"})
                at_pause = await page.evaluate("window.scrollY")
                await asyncio.sleep(0.25)
                self.assertLessEqual(abs(await page.evaluate("window.scrollY") - at_pause), 2)

                await controller._apply(page, {"action": "resume_scroll"})
                await page.wait_for_function("(before) => window.scrollY > before + 25", arg=at_pause, timeout=5000)
                await controller._apply(page, {"action": "stop_scroll"})
                at_stop = await page.evaluate("window.scrollY")
                await asyncio.sleep(0.25)
                self.assertLessEqual(abs(await page.evaluate("window.scrollY") - at_stop), 2)

                await controller._apply(page, {"action": "present_scroll", "direction": "up", "speed": "fast"})
                await page.wait_for_function("window.scrollY <= 1", timeout=5000)
                await controller._apply(page, {"action": "stop_scroll"})

                await controller._apply(page, {"action": "zoom_in"})
                self.assertAlmostEqual(float(await page.evaluate("document.documentElement.style.zoom")), 1.1)
                await controller._apply(page, {"action": "zoom_out"})
                self.assertAlmostEqual(float(await page.evaluate("document.documentElement.style.zoom")), 1.0)
            finally:
                await browser.close()

