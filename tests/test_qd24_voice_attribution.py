
import sys
from pathlib import Path

sys.path.insert(0, str(
    Path(__file__).resolve().parents[1] / "backend"
))

from spark_voice_answers import spoken_facts

def test_temporal_source_reference():
    payload = {
        "facts": [{
            "fact": "Synthetic machine is at Station A",
            "valid_at": "2026-11-30T09:00:00",
            "invalid_at": "2026-12-01T09:00:00",
            "episodes": ["QD24-SOURCE-731"]
        }]
    }

    answer = spoken_facts(payload, "No facts")

    assert "QD24-SOURCE-731" in answer
    assert "2026-12-01" in answer
    assert "superseded" in answer

def test_missing_reference_is_not_invented():
    payload = {
        "facts": [{
            "fact": "Synthetic machine is at Station B"
        }]
    }

    answer = spoken_facts(payload, "No facts")
    assert "Station B" in answer
    assert "QD24-SOURCE-731" not in answer
