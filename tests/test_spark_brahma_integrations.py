import sys
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from spark_ast_sandbox import validate_python_ast
from spark_local_llm import OllamaClient
from spark_openrouter import OpenRouterClient
from spark_sound_fx import SOUND_GENERATORS, ensure_holographic_sounds


def test_ast_sandbox_allows_safe_code_and_blocks_dangerous_patterns():
    ok = validate_python_ast("def add(a: int, b: int) -> int:\n    return a + b\n")
    assert ok.safe is True
    assert ok.reasons == ()

    bad = validate_python_ast(
        "import subprocess\nimport os\nos.system('whoami')\neval('1+1')\n"
    )
    assert bad.safe is False
    assert any("subprocess" in r for r in bad.reasons)
    assert any("os.system" in r for r in bad.reasons)
    assert any("eval" in r for r in bad.reasons)


def test_openrouter_rate_limit_cooldown_and_fallback():
    client = OpenRouterClient(api_key="test-key")
    assert client.configured() is True
    client.mark_rate_limited("model-a", now=100.0)
    assert client.is_rate_limited("model-a", now=120.0) is True
    assert client.is_rate_limited("model-a", now=200.0) is False

    resp_429 = MagicMock(status_code=429)
    resp_200 = MagicMock(status_code=200)
    resp_200.json.return_value = {"choices": [{"message": {"content": "hello from fallback"}}]}
    with patch("spark_openrouter.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__.return_value.post.side_effect = [resp_429, resp_200]
        result = client.chat([{"role": "user", "content": "hi"}], models=["m1", "m2"])
    assert result == {"ok": True, "model": "m2", "content": "hello from fallback"}


def test_ollama_client_health_handles_offline_daemon():
    client = OllamaClient(host="http://127.0.0.1:11434")
    with patch("spark_local_llm.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__.return_value.get.side_effect = ConnectionError("down")
        health = client.health()
    assert health == {"ok": False, "host": "http://127.0.0.1:11434", "models": []}


def test_sound_fx_generates_valid_44khz_mono_wavs(tmp_path):
    created = ensure_holographic_sounds(tmp_path)
    assert len(created) == len(SOUND_GENERATORS)
    for wav_path in created:
        with wave.open(str(wav_path), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == 44100
            assert wf.getnframes() > 0
