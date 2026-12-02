
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

import spark_learning_intelligence as intelligence

class RoutingTests(unittest.IsolatedAsyncioTestCase):

    def loop(self, utterance):
        return SimpleNamespace(
            _user_utterance=utterance,
            on_hermes_query=AsyncMock(
                return_value="Verified report"
            ),
            answer_mcp_tool=AsyncMock(
                return_value="Legacy result"
            )
        )

    async def test_corrects_wrong_model_selection(self):
        loop = self.loop(
            "Spark, report your cognitive intelligence using "
            "your verified execution memory."
        )
        result = await intelligence.cognitive_voice_answer(
            loop, "ask_hermes_experience",
            {"kind": "execution_status"}
        )
        self.assertEqual(result, "Verified report")
        loop.on_hermes_query.assert_awaited_once_with(
            "cognitive_report"
        )
        loop.answer_mcp_tool.assert_not_called()

    async def test_short_command(self):
        loop = self.loop("Report cognitive intelligence.")
        result = await intelligence.cognitive_voice_answer(
            loop, "ask_hermes_experience", {}
        )
        self.assertEqual(result, "Verified report")

    async def test_normal_hermes_request(self):
        loop = self.loop("Report Hermes status.")
        result = await intelligence.cognitive_voice_answer(
            loop, "ask_hermes_experience", {"kind": "status"}
        )
        self.assertEqual(result, "Legacy result")
        loop.on_hermes_query.assert_not_called()

    async def test_negation(self):
        loop = self.loop("Do not report cognitive intelligence")
        await intelligence.cognitive_voice_answer(
            loop, "ask_hermes_experience", {"kind": "status"}
        )
        loop.on_hermes_query.assert_not_called()

    async def test_missing_callback(self):
        loop = self.loop("Report cognitive intelligence")
        loop.on_hermes_query = None
        result = await intelligence.cognitive_voice_answer(
            loop, "ask_hermes_experience", {}
        )
        self.assertIn("HOLD", result)

if __name__ == "__main__":
    unittest.main()
