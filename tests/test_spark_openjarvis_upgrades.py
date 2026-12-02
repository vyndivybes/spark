import sys
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from spark_hardware_fit import recommend_local_models
from spark_inference_chain import FailoverRouter, InferenceEngine
from spark_model_router import register_dynamic_models, resolve_model_request
from spark_resource_telemetry import ResourceTelemetryTracker
from spark_status_routes import create_health_router


class _StubEngine(InferenceEngine):
    def __init__(self, name: str, healthy: bool, reply: str = "ok", fail_generate: bool = False) -> None:
        self.name = name
        self._healthy = healthy
        self._reply = reply
        self._fail = fail_generate

    def health(self):
        return {"ok": self._healthy}

    def list_models(self):
        return [f"{self.name}-model"]

    def generate(self, messages, model=None, **kwargs):
        if self._fail:
            raise RuntimeError("boom")
        return {"ok": True, "model": model or f"{self.name}-model", "content": self._reply}


def test_hardware_fit_tiers():
    high = recommend_local_models({"vram_gb": 16.0, "ram_gb": 32.0})
    assert high[0]["model"] == "qwen2.5:14b"
    compact = recommend_local_models({"vram_gb": 0.0, "ram_gb": 8.0})
    assert compact[0]["model"] == "llama3.2:3b"


def test_ollama_client_sends_bearer_token_when_api_key_set():
    from spark_local_llm import OllamaClient
    c = OllamaClient(host="https://ollama.com", api_key="test-ollama-key")
    assert c._headers() == {"Authorization": "Bearer test-ollama-key"}


def test_deepseek_harness_status_route():
    app = FastAPI()

    async def fake_status():
        return {"status": "running", "gemini_configured": True, "groq_configured": False, "live_model": "gemini-3.8-live"}

    app.include_router(create_health_router(fake_status))
    client = TestClient(app)
    r = client.get("/agents/deepseek-harness")
    assert r.status_code == 200
    body = r.json()
    assert "installed" in body and body["port"] == 3080

    with patch(
        "spark_deepseek_harness.run_deepseek_harness_headless",
        return_value={"ok": True, "exit_code": 0, "cwd": str(BACKEND_DIR.parent), "output": "done"},
    ):
        run_resp = client.post("/agents/deepseek-harness/run", json={"prompt": "summarize repository layout"})
    assert run_resp.status_code == 200
    assert run_resp.json()["ok"] is True
    assert run_resp.json()["output"] == "done"

    from spark_deepseek_harness import run_deepseek_harness_headless
    scoped_res = run_deepseek_harness_headless(
        "check tests",
        runner=lambda cmd, cwd, timeout: (0, "API_KEY=secret123\nall green", ""),
    )
    assert scoped_res["ok"] is True
    assert "secret123" not in scoped_res["output"]
    assert "API_KEY=<redacted>" in scoped_res["output"]


def test_failover_router_switches_when_primary_fails():
    router = FailoverRouter([
        _StubEngine("ollama", healthy=True, fail_generate=True),
        _StubEngine("openrouter", healthy=True, reply="backup answer"),
    ])
    res = router.generate([{"role": "user", "content": "hi"}])
    assert res["ok"] is True
    assert res["engine"] == "openrouter"
    assert res["fallback_used"] is True
    assert res["content"] == "backup answer"


def test_dynamic_model_discovery_and_strict_refusal():
    register_dynamic_models(["qwen2.5:14b"])
    assert resolve_model_request("qwen2.5:14b").ok is True
    assert resolve_model_request("opus 6").ok is False


def test_resource_telemetry_and_openai_compat_route():
    tracker = ResourceTelemetryTracker()
    tracker.record("ollama", "llama3.2:3b", 42.5, 10, 20, 0.0, ok=True)
    summary = tracker.summary()
    assert summary["turns"] == 1
    assert summary["avg_latency_ms"] == 42.5

    app = FastAPI()

    async def fake_status():
        return {"status": "running", "gemini_configured": True, "groq_configured": False, "live_model": "gemini-3.8-live"}

    app.include_router(create_health_router(fake_status))
    client = TestClient(app)

    fit = client.get("/hardware/fit")
    assert fit.status_code == 200
    assert "recommended_models" in fit.json()

    with patch("spark_inference_chain.FailoverRouter.generate", return_value={
        "ok": True, "engine": "ollama", "model": "llama3.2:3b", "content": "hello", "latency_ms": 12.0, "fallback_used": False
    }):
        chat = client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
    assert chat.status_code == 200
    assert chat.json()["choices"][0]["message"]["content"] == "hello"
