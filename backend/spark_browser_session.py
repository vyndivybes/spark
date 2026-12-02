"""Local browser sessions. No microphone, cloud model, or API key required."""
import asyncio
import base64
import contextlib
from urllib.parse import quote_plus, urlsplit


def destination(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("Enter a URL or search text, up to 4096 characters.")
    text = text.strip()
    if "://" not in text and "." in text and " " not in text:
        text = "https://" + text
    parsed = urlsplit(text)
    if parsed.scheme:
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")
        return text
    return "https://www.google.com/search?q=" + quote_plus(text)


PRESENTATION_SPEEDS = {"slow": 120, "normal": 240, "fast": 420}

_PRESENTATION_START = r"""({direction, speed}) => {
    const previous = window.__sparkPresenter;
    if (previous) {
        previous.active = false;
        window.cancelAnimationFrame(previous.frame);
    }
    const state = {velocity: (direction === 'down' ? 1 : -1) * speed,
                   active: true, paused: false, frame: 0, last: null};
    const tick = (timestamp) => {
        if (window.__sparkPresenter !== state || !state.active || state.paused) return;
        const max = Math.max(document.body?.scrollHeight || 0,
                             document.documentElement?.scrollHeight || 0) - window.innerHeight;
        const end = state.velocity > 0
            ? window.scrollY >= Math.max(0, max) - 1 : window.scrollY <= 1;
        if (end) { state.active = false; return; }
        if (state.last !== null) {
            // Cap gaps after hidden-tab throttling to avoid jumping several screens.
            const seconds = Math.min(0.1, (timestamp - state.last) / 1000);
            window.scrollBy(0, state.velocity * Math.max(0, seconds));
        }
        state.last = timestamp;
        state.frame = window.requestAnimationFrame(tick);
    };
    state.tick = tick;
    window.__sparkPresenter = state;
    state.frame = window.requestAnimationFrame(tick);
    return true;
}"""

_PRESENTATION_CONTROL = r"""(action) => {
    const state = window.__sparkPresenter;
    if (!state) return false;
    if (action === 'pause_scroll') {
        state.paused = true;
        window.cancelAnimationFrame(state.frame);
    } else if (action === 'resume_scroll' && state.active) {
        state.paused = false;
        state.last = null;
        window.cancelAnimationFrame(state.frame);
        state.frame = window.requestAnimationFrame(state.tick);
    } else if (action === 'stop_scroll') {
        state.active = false;
        state.paused = false;
        window.cancelAnimationFrame(state.frame);
    } else if (action === 'speed_up' || action === 'slow_down') {
        const factor = action === 'speed_up' ? 1.5 : (1 / 1.5);
        state.velocity = Math.sign(state.velocity) *
                         Math.max(60, Math.min(720, Math.abs(state.velocity) * factor));
    }
    return true;
}"""

_PRESENTATION_ZOOM = r"""(direction) => {
    const root = document.documentElement;
    const current = parseFloat(root.style.zoom) || 1;
    const next = Math.max(0.75, Math.min(1.5,
        Math.round((current + (direction === 'in' ? 0.1 : -0.1)) * 100) / 100));
    root.style.zoom = String(next);
    return next;
}"""


class BrowserSessions:
    def __init__(self, sio, allowed, launcher=None, interval=0.5):
        self.sio, self.allowed = sio, allowed
        self.launcher, self.interval = launcher, interval
        self.sessions = {}
        self.lock = asyncio.Lock()

    async def status(self, sid, session_id, state, message):
        await self.sio.emit("web_browser_status", {
            "session_id": session_id, "state": state, "message": message,
        }, room=sid)

    async def start(self, sid, data=None):
        data = data if isinstance(data, dict) else {}
        session_id = data.get("session_id")
        if not isinstance(session_id, str) or not 1 <= len(session_id) <= 100:
            return
        async with self.lock:
            current = self.sessions.get(sid)
            if current and current["id"] == session_id and not current["task"].done():
                return
            await self._stop(sid)
            if not self.allowed(sid):
                await self.status(sid, session_id, "error", "Authenticate and enable Web Agent in Settings.")
                return
            session = {"id": session_id, "queue": asyncio.Queue(maxsize=20)}
            self.sessions[sid] = session
            session["task"] = asyncio.create_task(self._run(sid, session))

    async def _stop(self, sid):
        session = self.sessions.pop(sid, None)
        if session:
            session["task"].cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await session["task"]

    async def stop(self, sid, data=None):
        async with self.lock:
            session = self.sessions.get(sid)
            # A delayed close must not stop a newer view.
            if data is not None and (not isinstance(data, dict) or not session
                                     or data.get("session_id") != session["id"]):
                return
            await self._stop(sid)

    async def close(self):
        async with self.lock:
            for sid in list(self.sessions):
                await self._stop(sid)

    async def command(self, sid, data):
        session = self.sessions.get(sid)
        if not session or not isinstance(data, dict) or data.get("session_id") != session["id"]:
            return
        if not self.allowed(sid):
            await self.stop(sid)
            await self.status(sid, session["id"], "error", "Browser access is disabled. Re-enable it and retry.")
            return
        if session["task"].done():
            await self.status(sid, session["id"], "error", "Browser stopped. Select Retry.")
            return
        try:
            session["queue"].put_nowait(data)
        except asyncio.QueueFull:
            await self.status(sid, session["id"], "ready", "Browser is busy. Wait before sending another command.")

    async def _apply(self, page, data):
        action = data.get("action", "navigate")
        if action == "navigate":
            await page.goto(destination(data.get("text", data.get("prompt"))), wait_until="domcontentloaded", timeout=20000)
        elif action == "back":
            await page.go_back(wait_until="domcontentloaded", timeout=20000)
        elif action == "forward":
            await page.go_forward(wait_until="domcontentloaded", timeout=20000)
        elif action == "reload":
            await page.reload(wait_until="domcontentloaded", timeout=20000)
        elif action == "click":
            x, y = data.get("x"), data.get("y")
            if not all(type(v) in (int, float) and 0 <= v <= 1 for v in (x, y)):
                raise ValueError("Invalid browser coordinates.")
            await page.mouse.click(x * 1440, y * 900)
        elif action == "type":
            text = data.get("text")
            if not isinstance(text, str) or len(text) > 4096:
                raise ValueError("Text must be at most 4096 characters.")
            await page.keyboard.insert_text(text)
        elif action == "key" and data.get("key") in ("Enter", "Tab", "Backspace", "Escape", "ArrowDown", "ArrowUp"):
            await page.keyboard.press(data["key"])
        elif action == "scroll":
            return await self._scroll(page, data)
        elif action == "inspect":
            return await page.evaluate("""() => {
                const visibleText = [];
                const landmarks = [];
                const elements = document.querySelectorAll('h1,h2,h3,h4,p,li,button,a,input,select,textarea,section,nav,main,[role=heading],[role=region],[role=button]');
                const buildSelector = (el) => {
                    if (el.id) return '#' + CSS.escape(el.id);
                    const tag = el.tagName.toLowerCase();
                    const aria = el.getAttribute('aria-label');
                    if (aria) return `${tag}[aria-label="${aria.replace(/"/g, '\\"')}"]`;
                    const role = el.getAttribute('role');
                    if (role) return `${tag}[role="${role}"]`;
                    return tag;
                };
                for (const element of elements) {
                    const rect = element.getBoundingClientRect();
                    if (!rect.width || !rect.height || rect.bottom <= 0 || rect.top >= innerHeight ||
                        rect.right <= 0 || rect.left >= innerWidth) continue;
                    const style = getComputedStyle(element);
                    if (style.visibility !== 'visible' || style.opacity === '0') continue;
                    const text = (element.innerText || element.getAttribute('aria-label') || '').trim().slice(0, 220);
                    if (text && visibleText.length < 25 && !visibleText.includes(text)) {
                        visibleText.push(text);
                    }
                    const tag = element.tagName.toLowerCase();
                    const isLandmark = /^h[1-4]$/.test(tag) || ['button', 'a', 'input', 'nav', 'main', 'section'].includes(tag) || element.hasAttribute('role');
                    if (isLandmark && landmarks.length < 30 && (text || element.id)) {
                        landmarks.push({
                            tag,
                            role: element.getAttribute('role') || (/^h[1-4]$/.test(tag) ? 'heading' : tag),
                            text: text.slice(0, 120),
                            selector: buildSelector(element),
                            bounds: {
                                x: Math.round(rect.left),
                                y: Math.round(rect.top),
                                width: Math.round(rect.width),
                                height: Math.round(rect.height),
                            },
                            viewport: { width: innerWidth, height: innerHeight },
                            url: location.href,
                        });
                    }
                }
                const max = Math.max(0, document.documentElement.scrollHeight - innerHeight);
                return {
                    title: document.title.slice(0, 220), url: location.href,
                    scroll: max ? Math.round(100 * Math.min(max, Math.max(0, scrollY)) / max) : null,
                    visibleText,
                    landmarks,
                };
            }""")
        elif action == "revalidate_landmark":
            return await self._revalidate_landmark(page, data)
        elif action == "present_scroll":
            direction = data.get("direction")
            speed = data.get("speed", "slow")
            if direction not in ("up", "down") or not isinstance(speed, str) or speed not in PRESENTATION_SPEEDS:
                raise ValueError("Choose up/down and slow/normal/fast presentation speed.")
            await page.evaluate(_PRESENTATION_START, {
                "direction": direction, "speed": PRESENTATION_SPEEDS[speed],
            })
        elif action in ("pause_scroll", "resume_scroll", "stop_scroll", "speed_up", "slow_down"):
            await page.evaluate(_PRESENTATION_CONTROL, action)
        elif action in ("zoom_in", "zoom_out"):
            await page.evaluate(_PRESENTATION_ZOOM, "in" if action == "zoom_in" else "out")
        else:
            raise ValueError("Unsupported browser command.")

    async def _scroll(self, page, data):
        direction = data.get("direction")
        target = data.get("target")
        selector = data.get("selector")
        container = data.get("container")
        load_more = bool(data.get("load_more", False))
        max_steps = data.get("max_steps", 5 if (target or selector or load_more) else 1)
        if type(max_steps) is not int or not 1 <= max_steps <= 10:
            raise ValueError("max_steps must be an integer between 1 and 10.")

        if target or selector or direction in ("to_heading", "to_element"):
            if not (isinstance(target, str) and target.strip()) and not (isinstance(selector, str) and selector.strip()):
                raise ValueError("Provide a target heading/text or CSS selector to scroll to.")
            target_text = target.strip() if isinstance(target, str) else ""
            target_selector = selector.strip() if isinstance(selector, str) else ""
            for step in range(1, max_steps + 1):
                res = await page.evaluate("""({targetText, targetSelector, containerSelector, headingOnly}) => {
                    const containerEl = containerSelector ? document.querySelector(containerSelector) : null;
                    if (containerSelector && !containerEl) {
                        return { found: false, moved: false, reason: 'container_not_found', scrollPercent: null };
                    }
                    const root = containerEl || document;
                    const needle = targetText.toLowerCase();
                    let match = null;
                    if (targetSelector) {
                        try { match = root.querySelector(targetSelector); } catch { return { found: false, moved: false, reason: 'invalid_selector', scrollPercent: null }; }
                    }
                    if (!match && needle) {
                        const headings = 'h1,h2,h3,h4,h5,h6,[role=heading]';
                        const candidates = root.querySelectorAll(headingOnly ? headings : headings + ',button,a,label,p,li,article,section,div');
                        for (const el of candidates) {
                            const txt = (el.innerText || el.textContent || '').trim();
                            if (el.getClientRects().length && txt.toLowerCase().includes(needle)) {
                                match = el;
                                if (txt.toLowerCase() === needle || el.matches(headings)) break;
                            }
                        }
                    }
                    if (match) {
                        match.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
                        const rect = match.getBoundingClientRect();
                        const scroller = containerEl || document.scrollingElement || document.documentElement;
                        const max = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
                        return {
                            found: true,
                            moved: true,
                            reason: 'target_found',
                            targetText: (match.innerText || match.textContent || '').trim().slice(0, 160),
                            tag: match.tagName.toLowerCase(),
                            bounds: { x: Math.round(rect.left), y: Math.round(rect.top), width: Math.round(rect.width), height: Math.round(rect.height) },
                            scrollPercent: max ? Math.round(100 * Math.min(max, Math.max(0, scroller.scrollTop)) / max) : 0,
                            scrollHeight: scroller.scrollHeight,
                        };
                    }
                    const scroller = containerEl || document.scrollingElement || document.documentElement;
                    const beforeTop = scroller.scrollTop;
                    const beforeHeight = scroller.scrollHeight;
                    const stepPx = Math.max(300, Math.round(scroller.clientHeight * 0.8));
                    scroller.scrollTop = Math.min(scroller.scrollHeight, beforeTop + stepPx);
                    const afterTop = scroller.scrollTop;
                    const max = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
                    return {
                        found: false,
                        moved: afterTop !== beforeTop,
                        reason: afterTop === beforeTop ? 'reached_end' : 'scrolling',
                        scrollPercent: max ? Math.round(100 * Math.min(max, Math.max(0, afterTop)) / max) : 0,
                        scrollHeightBefore: beforeHeight,
                        scrollHeightAfter: scroller.scrollHeight,
                    };
                }""", {"targetText": target_text, "targetSelector": target_selector, "containerSelector": container or "", "headingOnly": direction == "to_heading"})
                if res.get("found"):
                    res["action"] = "scroll"
                    res["steps"] = step
                    return res
                if res.get("reason") in ("container_not_found", "invalid_selector"):
                    res["action"] = "scroll"
                    res["steps"] = step
                    return res
                if res.get("reason") == "reached_end":
                    if load_more and step < max_steps:
                        await asyncio.sleep(0.15)
                        continue
                    res["action"] = "scroll"
                    res["reason"] = "target_not_found"
                    res["steps"] = step
                    return res
                if load_more:
                    await asyncio.sleep(0.1)
            return {"action": "scroll", "found": False, "moved": True, "reason": "target_not_found", "steps": max_steps}

        if direction in ("top", "bottom"):
            result = await page.evaluate("""({bottom, containerSelector}) => {
                const containerEl = containerSelector ? document.querySelector(containerSelector) : null;
                if (containerSelector && !containerEl) {
                    return { moved: false, reason: 'container_not_found', scrollPercent: null };
                }
                const scroller = containerEl || document.scrollingElement || document.documentElement;
                const beforeTop = scroller.scrollTop;
                const beforeHeight = scroller.scrollHeight;
                if (containerEl) {
                    containerEl.scrollTop = bottom ? containerEl.scrollHeight : 0;
                } else {
                    window.scrollTo({ top: bottom ? scroller.scrollHeight : 0, behavior: 'instant' });
                }
                const afterTop = scroller.scrollTop;
                const max = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
                return {
                    action: 'scroll',
                    direction: bottom ? 'bottom' : 'top',
                    moved: afterTop !== beforeTop,
                    reason: afterTop !== beforeTop ? 'scrolled' : (bottom ? 'already_at_bottom' : 'already_at_top'),
                    scrollPercent: max ? Math.round(100 * Math.min(max, Math.max(0, afterTop)) / max) : 0,
                    scrollHeightBefore: beforeHeight,
                    scrollHeightAfter: scroller.scrollHeight,
                };
            }""", {"bottom": direction == "bottom", "containerSelector": container or ""})
            return result
        elif direction in ("up", "down"):
            x, y = data.get("x"), data.get("y")
            if all(type(v) in (int, float) and 0 <= v <= 1 for v in (x, y)):
                await page.mouse.move(x * 1440, y * 900)
            if container or load_more:
                delta = 600 if direction == "down" else -600
                total_moved = False
                last_res = None
                for step in range(1, max_steps + 1):
                    last_res = await page.evaluate("""({delta, containerSelector}) => {
                        const containerEl = containerSelector ? document.querySelector(containerSelector) : null;
                        if (containerSelector && !containerEl) {
                            return { moved: false, reason: 'container_not_found', scrollPercent: null };
                        }
                        const scroller = containerEl || document.scrollingElement || document.documentElement;
                        const beforeTop = scroller.scrollTop;
                        const beforeHeight = scroller.scrollHeight;
                        scroller.scrollTop = beforeTop + delta;
                        const afterTop = scroller.scrollTop;
                        const max = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
                        return {
                            action: 'scroll',
                            direction: delta > 0 ? 'down' : 'up',
                            moved: afterTop !== beforeTop,
                            reason: afterTop !== beforeTop ? 'scrolled' : (delta > 0 ? 'reached_end' : 'reached_top'),
                            scrollPercent: max ? Math.round(100 * Math.min(max, Math.max(0, afterTop)) / max) : 0,
                            scrollHeightBefore: beforeHeight,
                            scrollHeightAfter: scroller.scrollHeight,
                        };
                    }""", {"delta": delta, "containerSelector": container or ""})
                    if last_res.get("moved"):
                        total_moved = True
                    if last_res.get("reason") == "container_not_found":
                        return last_res
                    if load_more and step < max_steps:
                        await asyncio.sleep(0.15)
                        grew = (last_res.get("scrollHeightAfter", 0) > last_res.get("scrollHeightBefore", 0))
                        if not last_res.get("moved") and not grew:
                            break
                    else:
                        break
                if last_res is not None:
                    last_res["moved"] = total_moved
                    last_res["steps"] = step
                return last_res
            await page.mouse.wheel(0, 600 if direction == "down" else -600)
            return {"action": "scroll", "direction": direction, "moved": True, "reason": "wheel_scrolled"}
        else:
            raise ValueError("Unsupported scroll direction.")

    async def _revalidate_landmark(self, page, data):
        selector = data.get("selector") or ""
        expected_text = (data.get("text") or "").strip()
        expected_url = (data.get("url") or "").strip()
        expected_bounds = data.get("bounds") if isinstance(data.get("bounds"), dict) else None
        if not selector and not expected_text:
            raise ValueError("Provide a landmark selector or text to revalidate.")
        return await page.evaluate("""({selector, expectedText, expectedUrl, expectedBounds}) => {
            if (expectedUrl && location.href !== expectedUrl) {
                return { valid: false, reason: 'url_changed', currentUrl: location.href, shifted: true };
            }
            let el = null;
            if (selector) {
                try { el = document.querySelector(selector); } catch { return { valid: false, reason: 'invalid_selector', shifted: true }; }
            }
            if (!el && expectedText) {
                const needle = expectedText.toLowerCase();
                for (const cand of document.querySelectorAll('h1,h2,h3,h4,button,a,input,nav,main,section,[role]')) {
                    const txt = (cand.innerText || cand.getAttribute('aria-label') || '').trim();
                    if (txt && txt.toLowerCase().includes(needle)) { el = cand; break; }
                }
            }
            if (!el) return { valid: false, reason: 'element_missing', shifted: true };
            const rect = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            if (!rect.width || !rect.height || style.visibility !== 'visible' || style.opacity === '0') {
                return { valid: false, reason: 'element_hidden', shifted: true };
            }
            const currentBounds = { x: Math.round(rect.left), y: Math.round(rect.top), width: Math.round(rect.width), height: Math.round(rect.height) };
            const matchedText = (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 120);
            if (expectedText && !matchedText.toLowerCase().includes(expectedText.toLowerCase())) {
                return { valid: false, reason: 'text_changed', matchedText, currentBounds, shifted: true };
            }
            let shifted = false;
            if (expectedBounds && typeof expectedBounds.x === 'number' && typeof expectedBounds.y === 'number') {
                shifted = Math.abs(currentBounds.x - expectedBounds.x) > 24 || Math.abs(currentBounds.y - expectedBounds.y) > 24;
            }
            return {
                valid: !shifted,
                reason: shifted ? 'layout_shifted' : 'verified',
                shifted,
                matchedText,
                currentBounds,
                currentUrl: location.href,
            };
        }""", {"selector": selector, "expectedText": expected_text, "expectedUrl": expected_url, "expectedBounds": expected_bounds})

    async def _run(self, sid, session):
        driver = browser = None
        session_id = session["id"]
        try:
            await self.status(sid, session_id, "starting", "Starting local Chromium...")
            if self.launcher:
                driver, browser = await self.launcher()
            else:
                from playwright.async_api import Error, async_playwright
                driver = await async_playwright().start()
                try:
                    browser = await driver.chromium.launch(headless=True, timeout=30000)
                except Error as error:
                    if "Executable doesn't exist" not in str(error):
                        raise
                    browser = await driver.chromium.launch(channel="chrome", headless=True, timeout=30000)
            page = await browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(10000)
            await page.set_content("<html><body style='background:#101820;color:#eee;font:32px sans-serif;padding:60px'><h1>SPARK local browser</h1><p>Enter a URL or search above to begin.</p><p>Click the view, then use Type to fill a field.</p></body></html>")
            await self.status(sid, session_id, "ready", "Local browser ready. URL and search need no AI key.")
            while True:
                if not self.allowed(sid):
                    raise PermissionError("Browser access is disabled. Authenticate and retry.")
                if page.is_closed():
                    raise RuntimeError("The browser page closed. Select Retry.")
                frame = await page.screenshot(type="jpeg", quality=65, timeout=10000)
                await self.sio.emit("web_browser_frame", {
                    "session_id": session_id, "image": base64.b64encode(frame).decode("ascii"),
                    "mime_type": "image/jpeg", "url": page.url,
                }, room=sid)
                try:
                    data = await asyncio.wait_for(session["queue"].get(), self.interval)
                except asyncio.TimeoutError:
                    continue
                try:
                    await self.status(sid, session_id, "busy", "Loading browser action...")
                    result = await self._apply(page, data)
                    if result is not None and self.allowed(sid):
                        await self.sio.emit("web_browser_inspection", {
                            "session_id": session_id, "result": result,
                        }, room=sid)
                    await self.status(sid, session_id, "ready", "Browser ready.")
                except Exception as exc:
                    # Navigation failures are recoverable; retain the live page.
                    await self.status(sid, session_id, "ready", f"Action failed: {exc}")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self.status(sid, session_id, "error", (
                f"Local browser unavailable: {exc}. In SPARK's Python environment run "
                "python -m pip install playwright then python -m playwright install chromium. Select Retry."
            ))
        finally:
            if browser:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(browser.close(), 5)
            if driver:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(driver.stop(), 5)


def register_browser_sessions(sio, allowed):
    sessions = BrowserSessions(sio, allowed)
    sio.on("start_web_browser", sessions.start)
    sio.on("stop_web_browser", sessions.stop)
    sio.on("web_browser_command", sessions.command)
    return sessions
