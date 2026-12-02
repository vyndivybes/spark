
import io
import sys
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

import web_agent

def test_missing_credentials_fail_closed(monkeypatch):
    monkeypatch.setattr(web_agent, "API_KEY", None)

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        web_agent.WebAgent()

def test_exact_coordinate_conversion(monkeypatch):
    monkeypatch.setattr(web_agent, "API_KEY", "synthetic")

    monkeypatch.setattr(
        web_agent.genai, "Client",
        lambda **kwargs: SimpleNamespace()
    )

    agent = web_agent.WebAgent()

    for normalized, dimension, expected in [
        (0, 1920, 0),
        (250, 1920, 480),
        (500, 1920, 960),
        (750, 1920, 1440)
    ]:
        assert agent.denormalize_x(normalized, dimension) == expected

    for normalized, dimension, expected in [
        (0, 1080, 0),
        (250, 1080, 270),
        (500, 1080, 540),
        (750, 1080, 810)
    ]:
        assert agent.denormalize_y(normalized, dimension) == expected

def test_actual_local_browser_navigation_capture_and_scroll():
    from playwright.async_api import async_playwright
    from PIL import Image

    async def exercise():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)

            try:
                page = await browser.new_page(
                    viewport={"width": 800, "height": 600}
                )

                await page.goto(
                    "data:text/html,<title>QE731</title>"
                    "<body><h1>SPARK Qualification</h1>"
                    "<div style='height:3000px'>Synthetic content</div>"
                    "</body>"
                )

                assert await page.title() == "QE731"

                assert await page.locator("h1").inner_text() == (
                    "SPARK Qualification"
                )

                initial = await page.evaluate("window.scrollY")
                assert initial == 0

                await page.evaluate("window.scrollTo(0, 700)")

                assert await page.evaluate("window.scrollY") == 700

                data = await page.screenshot()

                with Image.open(io.BytesIO(data)) as image:
                    assert image.size == (800, 600)

            finally:
                await browser.close()

    asyncio.run(asyncio.wait_for(exercise(), timeout=45))
