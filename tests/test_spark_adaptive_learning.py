
import os
import sys
import json
import runpy
import hashlib
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

import spark_adaptive_voice as adaptive

base = Path(os.environ["LOCALAPPDATA"]) / "SPARK" / "q110"

LearningStore = runpy.run_path(
    str(base / "qa_learning.py")
)["LearningStore"]

class LiveLearningTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = LearningStore(
            self.root / "learning.sqlite"
        )

    def tearDown(self):
        self.temp.cleanup()

    def output(self):
        return "\n".join(
            json.dumps({
                "case": task,
                "engine": engine,
                "actual": value,
                "status": "PASS",
                "execution_authorized": False
            })
            for task, (engine, value)
            in adaptive.EXPECTED.items()
        )

    def test_verified_outcomes_retained(self):
        result = adaptive.retain_result(
            0, self.output(), self.root
        )
        self.assertIn("Execution memory saved", result)
        self.assertEqual(
            sum(r["passed"] for r in self.store.summary()), 5
        )

    def test_invalid_result_retained_as_hold(self):
        adaptive.retain_result(
            0, "fake receipt", self.root
        )
        rows = self.store.summary()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["held"], 1)

    def test_receipt_integrity(self):
        adaptive.retain_result(
            0, self.output(), self.root
        )
        path = next(
            (self.root / "live-outcomes").glob("*.json")
        )
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.stem
        )

    def test_separate_runs_retained(self):
        for _ in range(2):
            adaptive.retain_result(
                0, self.output(), self.root
            )
        self.assertEqual(
            sum(r["total"] for r in self.store.summary()), 10
        )

if __name__ == "__main__":
    unittest.main()
