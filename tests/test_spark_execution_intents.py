
import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_workbench_voice import parse_workbench_command

class ExecutionIntentTests(unittest.TestCase):
    def test_execution_intents(self):
        commands = {
            "check hermes execution status": "execution_status",
            "run hermes local execution qualification": "execution_local",
            "verify hermes engineering denial": "execution_denied"
        }

        for text, kind in commands.items():
            self.assertEqual(
                parse_workbench_command(text),
                {
                    "action": "hermes_experience",
                    "payload": {"kind": kind}
                },
                "EXECUTION_INTENT_MISSING"
            )

    def test_unrestricted_execution_not_enabled(self):
        result = parse_workbench_command(
            "execute arbitrary shell commands with hermes"
        )
        self.assertNotIn(
            (result or {}).get("payload", {}).get("kind"),
            ["execution_status", "execution_local",
             "execution_denied"]
        )

if __name__ == "__main__":
    unittest.main()
