
import sys
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_engineering_recovery import recover

def fixture():
    def cases(rows):
        return [
            {
                "inputs": list(values),
                "actual": expected,
                "expected": expected,
                "pass": True
            }
            for values, expected in rows
        ]

    candidate = "quantity * unit_cost + setup_fee"

    return {
        "stage": "OM10-E2-E5",
        "status": "PASS",
        "cloud_enabled": False,
        "repository_modified": False,
        "accepted_candidate": candidate,
        "attempts": [
            {
                "attempt": 1,
                "origin": "injected_fixture",
                "status": "RETRY"
            },
            {
                "attempt": 2,
                "origin": "ollama",
                "status": "PASS",
                "feedback": "Correction required",
                "candidate": candidate,
                "training": cases([
                    ((10,100,50),1050),
                    ((5,200,0),1000),
                    ((0,500,100),100),
                    ((1,1,1),2)
                ]),
                "unseen": cases([
                    ((7,113,29),820),
                    ((25,80,15),2015),
                    ((0,0,0),0)
                ])
            }
        ]
    }

class RecoveryTests(unittest.TestCase):

    def test_missing_history(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(
                recover(Path(folder))["status"], "READY"
            )

    def test_valid_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "completed" / "qualification.json"
            path.parent.mkdir()
            path.write_text(json.dumps(fixture()))

            result = recover(root)

            self.assertEqual(result["status"], "HISTORICAL_PASS")
            self.assertEqual(result["tests_passed"], 7)

    def test_invalid_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "completed" / "qualification.json"
            path.parent.mkdir()

            report = fixture()
            report["attempts"][-1]["training"][0]["actual"] = 999
            path.write_text(json.dumps(report))

            self.assertEqual(
                recover(root)["status"], "HOLD"
            )

    def test_cloud_evidence_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "completed" / "qualification.json"
            path.parent.mkdir()

            report = fixture()
            report["cloud_enabled"] = True
            path.write_text(json.dumps(report))

            self.assertEqual(
                recover(root)["status"], "HOLD"
            )

if __name__ == "__main__":
    unittest.main()
