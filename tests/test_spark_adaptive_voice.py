
import ast
import sys
import json
import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import spark_adaptive_voice as adaptive

class QualificationTests(unittest.IsolatedAsyncioTestCase):

    async def check_route(self, provider, sid="owner"):

        tree = ast.parse(
            (ROOT / "backend/server.py").read_text(
                encoding="utf-8-sig"
            )
        )

        fn = next(
            n for n in tree.body
            if isinstance(n, ast.AsyncFunctionDef)
            and n.name == "user_input"
        )

        fn.decorator_list = []

        emit = AsyncMock()

        loop = SimpleNamespace(
            owner_sid="owner",
            provider=provider,
            session=True,
            handle_text=AsyncMock()
        )

        ns = {
            "asyncio": asyncio,
            "audio_loop": loop,
            "SETTINGS": {},
            "sio": SimpleNamespace(
                emit=emit,
                manager=SimpleNamespace(
                    is_connected=lambda *a: True
                )
            )
        }

        exec(compile(
            ast.Module(body=[fn], type_ignores=[]),
            "<handler-test>", "exec"
        ), ns)

        with patch.dict(sys.modules, {
            "spark_tool_trace": SimpleNamespace(
                record=lambda *a, **k: None
            )
        }), patch.object(
            adaptive, "run_qualification",
            return_value="VERIFIED_FIXTURE"
        ) as run:

            await ns["user_input"](
                sid,
                {"text": "Run Adaptive Intelligence qualification."}
            )

            if sid == "owner":
                self.assertEqual(
                    run.call_count, 1,
                    "ADAPTIVE_ROUTE_NOT_INTERCEPTED"
                )
                emit.assert_awaited_once_with(
                    "transcription",
                    {"sender": "Spark", "text": "VERIFIED_FIXTURE"},
                    room=sid
                )
                loop.handle_text.assert_not_called()
            else:
                run.assert_not_called()
                emit.assert_not_called()

    async def test_groq_route(self):
        await self.check_route("groq")

    async def test_gemini_route(self):
        await self.check_route("gemini")

    async def test_wrong_owner_denied(self):
        await self.check_route("gemini", "other")

    def test_negation(self):
        self.assertFalse(adaptive.recognize(
            "Do not run adaptive intelligence qualification."
        ))

    def test_fake_receipt_rejected(self):
        self.assertIn("HOLD", adaptive.summarize(
            0, "QA4_EXECUTION: 5 / 5"
        ))

    def test_valid_results(self):
        rows = [
            json.dumps({
                "case": name,
                "engine": engine,
                "actual": expected,
                "status": "PASS",
                "execution_authorized": False
            })
            for name, (engine, expected)
            in adaptive.EXPECTED.items()
        ]

        self.assertIn(
            "5/5", adaptive.summarize(0, "\n".join(rows))
        )

if __name__ == "__main__":
    unittest.main()
