"""Modular status and diagnostics helpers/routes for SPARK server."""

import asyncio
import os
import platform
import sys
from fastapi import APIRouter, Body, Header
from fastapi.responses import JSONResponse


def telegram_status_payload(worker):
    """Non-secret Telegram health for the local cockpit and HTTP status."""
    if worker is None:
        return {
            "ok": True,
            "configured": False,
            "state": "unconfigured",
            "polling": False,
            "transport": "long_polling",
            "message": "Telegram is not enrolled on this PC.",
        }
    try:
        status_data = worker.status()
    except Exception:
        return {
            "ok": False,
            "configured": True,
            "state": "error",
            "polling": False,
            "transport": "long_polling",
            "message": "Telegram status is temporarily unavailable.",
        }
    allowed = (
        "state", "polling", "configured", "token_present", "bot_username",
        "authorized_chat_id", "pairing", "last_poll", "last_inbound",
        "last_outbound", "last_failure", "consecutive_failures",
        "processed_updates", "model", "voice", "started_at", "conversation",
        "delivery", "offset", "last_digest",
    )
    payload = {key: status_data[key] for key in allowed if key in status_data}
    payload.update(
        ok=True,
        transport="long_polling",
        commands=[
            "start", "help", "status", "digest", "missions",
            "agents", "integrations", "memory",
        ],
    )
    return payload


def create_health_router(status_provider, *, inference_journal=None, governance_store=None, on_bridge_toggle=None):
    """Create a read-only FastAPI router exposing /health/details and /providers/health."""
    router = APIRouter()

    @router.get("/health/details")
    async def health_details():
        base = await status_provider()
        return {
            **base,
            "runtime": {
                "python_version": platform.python_version(),
                "platform": sys.platform,
            },
        }

    @router.get("/providers/health")
    async def providers_health():
        import asyncio
        from spark_openrouter import OpenRouterClient
        from spark_local_llm import OllamaClient
        from spark_deepseek_harness import deepseek_harness_status

        base = await status_provider()
        openrouter = OpenRouterClient()
        ollama = OllamaClient()
        ollama_health, dsh_health = await asyncio.gather(
            asyncio.to_thread(ollama.health),
            asyncio.to_thread(deepseek_harness_status),
        )
        if inference_journal is not None:
            from spark_inference_receipts import model_monitor
            observations = await asyncio.to_thread(model_monitor, inference_journal, ollama_health)
            ollama_health = {**ollama_health, "observed_models": observations}
        return {
            "gemini_configured": bool(base.get("gemini_configured")),
            "groq_configured": bool(base.get("groq_configured")),
            "openrouter_configured": openrouter.configured(),
            "ollama": ollama_health,
            "deepseek_harness": dsh_health,
        }

    @router.get("/agents/deepseek-harness")
    async def get_deepseek_harness():
        from spark_deepseek_harness import deepseek_harness_status
        return deepseek_harness_status()

    @router.post("/agents/deepseek-harness/start")
    async def launch_deepseek_harness():
        from spark_deepseek_harness import start_deepseek_harness
        res = start_deepseek_harness()
        return res if res.get("ok") else JSONResponse(res, status_code=503)

    @router.post("/agents/deepseek-harness/run")
    async def execute_deepseek_harness(payload: dict = Body(default={})):
        import asyncio
        from spark_deepseek_harness import run_deepseek_harness_headless

        prompt = str((payload or {}).get("prompt") or "")
        cwd = (payload or {}).get("cwd")
        timeout = min(max(float((payload or {}).get("timeout") or 180.0), 5.0), 600.0)
        res = await asyncio.to_thread(run_deepseek_harness_headless, prompt, cwd, timeout)
        if not res.get("ok") and res.get("exit_code") is None:
            return JSONResponse(res, status_code=400)
        return res

    @router.get("/model")
    async def get_active_model():
        from spark_model_router import format_model_chip
        base = await status_provider()
        model_id = os.environ.get("SPARK_RUNTIME_MODEL") or base.get("live_model") or "gemini-3.8-live"
        return {"model": model_id, "chip": format_model_chip(model_id), "runtime_override": bool(os.environ.get("SPARK_RUNTIME_MODEL"))}

    @router.post("/model")
    async def swap_active_model(payload: dict = Body(default={})):
        from spark_model_router import format_model_chip, resolve_model_request
        base = await status_provider()
        default_model = base.get("live_model") or "gemini-3.8-live"
        query = str((payload or {}).get("model") or "")
        res = resolve_model_request(query, default_model=default_model)
        if not res.ok:
            return JSONResponse({"ok": False, "message": res.message}, status_code=400)
        if res.model_id == default_model and query.strip().lower() in ("default", "normal", "reset", "normal brain", "go back to your normal brain"):
            os.environ.pop("SPARK_RUNTIME_MODEL", None)
        else:
            os.environ["SPARK_RUNTIME_MODEL"] = res.model_id
        return {"ok": True, "model": res.model_id, "chip": format_model_chip(res.model_id), "message": res.message}

    @router.get("/hardware/fit")
    async def hardware_fit():
        from spark_hardware_fit import detect_hardware_profile, recommend_local_models
        from spark_local_llm import OllamaClient
        from spark_model_router import register_dynamic_models

        profile = detect_hardware_profile()
        ollama = OllamaClient().health()
        if ollama.get("ok") and ollama.get("models"):
            register_dynamic_models(ollama["models"], provider="ollama")
        return {
            "hardware": profile,
            "recommended_models": recommend_local_models(profile),
            "ollama": ollama,
        }

    @router.get("/telemetry/resources")
    async def resource_telemetry():
        from spark_resource_telemetry import GLOBAL_TELEMETRY
        return GLOBAL_TELEMETRY.summary()

    @router.get("/bridges/status")
    async def bridges_status():
        from pathlib import Path
        from spark_bridge_switches import BridgeSwitchStore
        root = Path(inference_journal).parent if inference_journal is not None else Path.home() / ".spark"
        return BridgeSwitchStore(root / "bridge-switches.json").status()

    @router.post("/bridges/toggle")
    async def bridges_toggle(payload: dict = Body(default={})):
        import inspect
        from pathlib import Path
        from spark_bridge_switches import BridgeSwitchStore
        bridge_id = str((payload or {}).get("id") or "").strip()
        if not isinstance((payload or {}).get("enabled"), bool):
            return JSONResponse({"ok": False, "error": "enabled must be a boolean."}, status_code=400)
        enabled = bool(payload["enabled"])
        root = Path(inference_journal).parent if inference_journal is not None else Path.home() / ".spark"
        res = BridgeSwitchStore(root / "bridge-switches.json").set_enabled(bridge_id, enabled)
        if not res.get("ok"):
            return JSONResponse(res, status_code=400)
        if on_bridge_toggle is not None:
            maybe_coro = on_bridge_toggle(bridge_id, enabled)
            if inspect.isawaitable(maybe_coro):
                await maybe_coro
        return res

    @router.post("/v1/chat/completions")
    async def openai_compat_chat(
        payload: dict = Body(default={}),
        idempotency_key: str | None = Header(default=None),
    ):
        from spark_inference_chain import FailoverRouter, OllamaEngine, OpenAICodexEngine, OpenRouterEngine
        from spark_resource_telemetry import GLOBAL_TELEMETRY

        messages = (payload or {}).get("messages") or []
        if not isinstance(messages, list) or not messages:
            return JSONResponse({"error": {"message": "messages must be a non-empty list."}}, status_code=400)
        requested_model = (payload or {}).get("model")
        selected_by = "caller_explicit" if requested_model and requested_model != "auto" else "policy_always_local"
        candidate_key = None
        bound_revision = None
        ollama_engine = OllamaEngine()
        engines = [ollama_engine, OpenRouterEngine()]
        if (not requested_model or requested_model == "auto") and governance_store is not None:
            ollama_health = await asyncio.to_thread(ollama_engine.health)
            binding = await asyncio.to_thread(
                governance_store.active_binding, "chat_completion", health=ollama_health
            )
            if binding is None:
                raw_binding = await asyncio.to_thread(governance_store.active_binding, "chat_completion")
                groq_key = os.environ.get("GROQ_API_KEY", "").strip()
                if raw_binding is not None and groq_key and len(str(raw_binding.get("revision") or "")) != 64:
                    groq_engine = OpenAICodexEngine(
                        api_key=groq_key,
                        base_url=os.environ.get("SPARK_GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
                        default_model=raw_binding["model"],
                    )
                    engines = [groq_engine, ollama_engine, OpenRouterEngine()]
                    requested_model = raw_binding["model"]
                    selected_by = "governed_binding"
                    candidate_key = raw_binding["key"]
                    bound_revision = raw_binding["revision"]
            else:
                requested_model = binding["model"]
                selected_by = "governed_binding"
                candidate_key = binding["key"]
                bound_revision = binding["revision"]
        gen_kwargs = {}
        if (payload or {}).get("response_format") is not None:
            gen_kwargs["response_format"] = payload["response_format"]
        if (payload or {}).get("temperature") is not None:
            gen_kwargs["options"] = {"temperature": float(payload["temperature"])}
        router_chain = FailoverRouter(engines)
        result = await asyncio.to_thread(router_chain.generate, messages, model=requested_model, **gen_kwargs)
        if inference_journal is not None:
            from spark_inference_receipts import record_local_completion
            await asyncio.to_thread(
                record_local_completion, inference_journal, result,
                request_id=idempotency_key, messages=messages, requested_model=requested_model,
            )
        prompt_chars = sum(len(str(m.get("content", ""))) for m in messages if isinstance(m, dict))
        if not result.get("ok"):
            GLOBAL_TELEMETRY.record("none", str(requested_model or "auto"), 0.0, prompt_chars, 0, 0.0, ok=False)
            return JSONResponse({"error": {"message": result.get("error", "Inference unavailable.")}}, status_code=503)
        content = str(result.get("content", ""))
        GLOBAL_TELEMETRY.record(
            str(result.get("engine", "unknown")),
            str(result.get("model", "")),
            float(result.get("latency_ms", 0.0)),
            prompt_chars,
            len(content),
            0.0,
            ok=True,
        )
        return {
            "object": "chat.completion",
            "model": result.get("model"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "spark_meta": {
                "engine": result.get("engine"),
                "latency_ms": result.get("latency_ms"),
                "fallback_used": result.get("fallback_used"),
                "selected_by": selected_by,
                "candidate_key": candidate_key,
                "bound_revision": bound_revision,
            },
        }

    return router
