
import ast
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import spark_cinematic_tools as cinematic

NAME = "get_cognitive_intelligence_report"

class DedicatedCognitiveTests(unittest.TestCase):

    def test_provider_registration(self):
        with patch.dict(os.environ, {
            "SPARK_ENABLE_HERMES": "1"
        }):
            declarations = cinematic.live_function_declarations()

            matches = [
                d for d in declarations
                if d["name"] == NAME
            ]

            self.assertEqual(len(matches), 1)

            self.assertTrue(
                cinematic.allowed_live_tool(
                    "cinematic_tools", NAME
                )
            )

            self.assertEqual(
                matches[0]["parameters"]["properties"]
                ["kind"]["enum"],
                ["cognitive_report"]
            )

    def test_disabled_integration(self):
        with patch.dict(os.environ, {
            "SPARK_ENABLE_HERMES": "0"
        }):
            self.assertFalse(
                cinematic.allowed_live_tool(
                    "cinematic_tools", NAME
                )
            )

    def test_legacy_contract_preserved(self):
        with patch.dict(os.environ, {
            "SPARK_ENABLE_HERMES": "1"
        }):
            declaration = next(
                d for d in cinematic.live_function_declarations()
                if d["name"] == "ask_hermes_experience"
            )

            self.assertEqual(
                set(declaration["parameters"]["properties"]
                    ["kind"]["enum"]),
                {
                    "skills", "memories", "status",
                    "execution_status", "execution_local",
                    "execution_denied"
                }
            )

    def test_runtime_registry(self):
        tree = ast.parse(
            (ROOT / "backend/spark.py").read_text(
                encoding="utf-8-sig"
            )
        )

        registry = next(
            n.value for n in tree.body
            if isinstance(n, ast.Assign)
            and any(
                isinstance(t, ast.Name)
                and t.id == "MCP_VOICE_TOOLS"
                for t in n.targets
            )
        )

        entries = {
            k.value: v
            for k,v in zip(registry.keys, registry.values)
            if isinstance(k, ast.Constant)
        }

        self.assertIn(NAME, entries)

        entry = ast.literal_eval(entries[NAME])

        self.assertEqual(
            entry["choices"], ("cognitive_report",)
        )

        self.assertEqual(
            entry["callback"], "on_hermes_query"
        )

if __name__ == "__main__":
    unittest.main()
