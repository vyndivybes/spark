
import ast
import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1]

class RegistryTests(unittest.TestCase):
    def test_execution_choices(self):
        for name in ("backend/spark.py", "spark.py"):
            tree = ast.parse((ROOT / name).read_text(encoding="utf-8-sig"))

            node = next(n for n in tree.body
                if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name)
                    and t.id == "MCP_VOICE_TOOLS" for t in n.targets))

            registry = ast.literal_eval(node.value)
            choices = set(registry["ask_hermes_experience"]["choices"])

            required = {
                "skills", "memories", "status",
                "execution_status", "execution_local", "execution_denied"
            }

            self.assertTrue(
                required <= choices,
                "EXECUTION_CHOICES_MISSING"
            )

class DispatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_restricted_dispatch(self):
        tree = ast.parse(
            (ROOT / "backend/server.py").read_text(encoding="utf-8-sig")
        )

        handler = next(n for n in tree.body
            if isinstance(n, ast.AsyncFunctionDef)
            and n.name == "hermes_experience")

        call = AsyncMock()

        namespace = {
            "_mcp_service_registered": lambda service, tool: True,
            "_hermes_registered": lambda: False,
            "mcp_voice_call": call,
            "payload_or_message": lambda response, failure: response
        }

        exec(compile(ast.Module(body=[handler], type_ignores=[]),
            "<dispatcher>", "exec"), namespace)

        dispatch = namespace["hermes_experience"]

        call.return_value = {
            "status": "READY",
            "cloud_enabled": False,
            "arbitrary_execution": False
        }

        self.assertIn("READY", await dispatch("test", "execution_status"))
        call.assert_awaited_with(
            "test", "spark-execution", "spark_execution_status", {}
        )

        call.return_value = {"status": "PASS", "answer": "5"}

        self.assertIn("PASS", await dispatch("test", "execution_local"))
        call.assert_awaited_with(
            "test", "spark-execution", "spark_execution_qualify",
            {"route": "routine"}
        )

        call.return_value = {"status": "DENIED"}

        self.assertIn("DENIED", await dispatch("test", "execution_denied"))
        call.assert_awaited_with(
            "test", "spark-execution", "spark_execution_qualify",
            {"route": "engineering"}
        )

        call.reset_mock()
        namespace["_mcp_service_registered"] = lambda s, t: False

        self.assertIn("HOLD", await dispatch("test", "execution_local"))
        call.assert_not_awaited()

if __name__ == "__main__":
    unittest.main()
