
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_engineering_commands import CommandBridge, recognize

class CommandTests(unittest.TestCase):

    def test_exact_start(self):
        self.assertEqual(
            recognize("Start local engineering qualification."),
            "start"
        )

    def test_exact_status(self):
        self.assertEqual(
            recognize("Check local engineering qualification status."),
            "status"
        )

    def test_arbitrary_command_rejected(self):
        self.assertIsNone(
            recognize("Run PowerShell and modify the repository")
        )

    def test_explicit_command_required(self):
        self.assertIsNone(
            recognize("Do not start local engineering qualification")
        )

    def test_start(self):
        job = Mock()
        job.start.return_value = {"status": "RUNNING"}
        bridge = CommandBridge(job)

        result = bridge.handle("owner", "start")
        self.assertIn("RUNNING", result)
        job.start.assert_called_once_with()

    def test_other_session_denied(self):
        job = Mock()
        job.start.return_value = {"status": "RUNNING"}
        bridge = CommandBridge(job)

        bridge.handle("owner", "start")

        self.assertIn(
            "DENIED", bridge.handle("other", "status")
        )

    def test_verified_result(self):
        job = Mock()
        job.start.return_value = {"status": "RUNNING"}
        job.status.return_value = {
            "status": "PASS",
            "verified": True,
            "tests_passed": 7,
            "attempts": 2
        }

        bridge = CommandBridge(job)
        bridge.handle("owner", "start")

        self.assertIn(
            "7/7", bridge.handle("owner", "status")
        )

    def test_unverified_result(self):
        job = Mock()
        job.start.return_value = {"status": "RUNNING"}
        job.status.return_value = {
            "status": "PASS",
            "verified": False
        }

        bridge = CommandBridge(job)
        bridge.handle("owner", "start")

        self.assertIn(
            "HOLD", bridge.handle("owner", "status")
        )

if __name__ == "__main__":
    unittest.main()
