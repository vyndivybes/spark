
import ast
import sys
import asyncio
import unittest
import textwrap
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from spark_engineering_commands import recognize

class DispatchTests(unittest.IsolatedAsyncioTestCase):

    def dispatcher(self):
        tree = ast.parse(
            (ROOT / "backend/spark.py").read_text(
                encoding="utf-8-sig"
            )
        )

        matches = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.If)
            and ast.unparse(n.test) ==
                "recognize(engineering_utterance) is not None and self.on_workspace_action"
        ]

        self.assertEqual(len(matches), 1)

        source = (
            "async def dispatch(self, session):\n"
            "    engineering_utterance = self._user_utterance.strip()\n"
            + textwrap.indent(ast.unparse(matches[0]), "    ")
        )

        namespace = {
            "recognize": recognize,
            "asyncio": asyncio
        }

        exec(source, namespace)
        return namespace["dispatch"]

    def fixture(self):
        loop = SimpleNamespace(
            _user_utterance="Start local engineering qualification.",
            _graphify_dispatched=False,
            on_workspace_action=AsyncMock(
                return_value={"text": "Engineering qualification RUNNING."}
            )
        )

        session = SimpleNamespace(
            send_client_content=AsyncMock()
        )

        return loop, session

    async def test_stale_command_not_repeated(self):
        dispatch = self.dispatcher()
        loop, session = self.fixture()

        await dispatch(loop, session)
        await dispatch(loop, session)

        self.assertEqual(
            loop.on_workspace_action.await_count,
            1,
            "STALE_COMMAND_REPLAY"
        )

    async def test_new_command_accepted(self):
        dispatch = self.dispatcher()
        loop, session = self.fixture()

        await dispatch(loop, session)

        loop._user_utterance = (
            "Check local engineering qualification status."
        )

        await dispatch(loop, session)

        self.assertEqual(
            loop.on_workspace_action.await_count, 2
        )

    async def test_negated_command_rejected(self):
        dispatch = self.dispatcher()
        loop, session = self.fixture()

        loop._user_utterance = (
            "Do not start local engineering qualification."
        )

        await dispatch(loop, session)

        loop.on_workspace_action.assert_not_awaited()

if __name__ == "__main__":
    unittest.main()
