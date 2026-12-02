
import sys
import json
import sqlite3
import hashlib
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_learning_intelligence import (
    recognize, inspect_learning
)

class CognitiveLearningTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

        with closing(sqlite3.connect(
            self.root / "learning.sqlite"
        )) as db, db:

            db.execute("""
                CREATE TABLE outcomes (
                    task TEXT, engine TEXT, status TEXT,
                    evidence TEXT, recorded_at TEXT
                )
            """)

            db.executemany(
                "INSERT INTO outcomes VALUES (?,?,?,?,?)",
                [
                    ("QA02","ollama","FAIL","a"*64,"fixture"),
                    ("QA02","nemotron_free","PASS","b"*64,"fixture")
                ]
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_command(self):
        self.assertTrue(recognize(
            "Report cognitive intelligence."
        ))

    def test_negation(self):
        self.assertFalse(recognize(
            "Do not report cognitive intelligence."
        ))

    def test_comparable_cases(self):
        result = inspect_learning(self.root)
        self.assertEqual(len(result["comparisons"]), 1)
        self.assertEqual(result["review_required"], ["QA02"])

    def test_no_policy_mutation(self):
        result = inspect_learning(self.root)
        self.assertFalse(result["policy_change"])
        self.assertFalse(result["execution_authorized"])

    def test_receipt_verification(self):

        folder = self.root / "live-outcomes"
        folder.mkdir()

        raw = json.dumps({
            "source": "live_adaptive_qualification",
            "execution_authorized": False,
            "results": [{
                "task": "planning",
                "engine": "ollama",
                "status": "PASS"
            }]
        }).encode()

        digest = hashlib.sha256(raw).hexdigest()
        path = folder / (digest + ".json")
        path.write_bytes(raw)

        with closing(sqlite3.connect(
            self.root / "learning.sqlite"
        )) as db, db:

            db.execute(
                "INSERT INTO outcomes VALUES (?,?,?,?,?)",
                ("planning","ollama","PASS",digest,"fixture")
            )

        self.assertEqual(
            inspect_learning(self.root)["receipt_matched"], 1
        )

        path.write_bytes(raw + b"tampered")

        with self.assertRaises(ValueError):
            inspect_learning(self.root)

if __name__ == "__main__":
    unittest.main()
