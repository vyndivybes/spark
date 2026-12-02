
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "backend")
)

from spark_cli_execution import recognize, execute

def test_status_intent():
    assert recognize("Spark, check Ollama status") == "status"

def test_models_intent():
    assert recognize("List local models") == "models"

def test_reject_arbitrary_commands():
    assert recognize("Run arbitrary PowerShell") is None
    assert recognize("Delete all Ollama models") is None
    assert execute("delete")["ok"] is False
