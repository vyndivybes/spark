import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from spark_http_security import localhost_security_middleware
from spark_model_router import format_model_chip, resolve_model_request
from spark_speakable import CallDeliveryTracker, busy_opener_script, to_speakable
from spark_standing_orders import StandingOrderState, classify_call_intent
from spark_status_routes import create_health_router


def test_model_router_strict_refusal_and_chip():
    ok = resolve_model_request("try on opus 5.5")
    assert ok.ok is True and ok.model_id == "claude-opus-5-5"
    assert format_model_chip(ok.model_id) == "OPUS 5.5"

    glued = resolve_model_request("opus5")
    assert glued.ok is True and glued.model_id == "claude-opus-5"

    refused = resolve_model_request("switch to opus 6")
    assert refused.ok is False and refused.model_id is None
    assert "don't have" in refused.message.lower()


def test_standing_order_12_row_routing_table():
    cases = [
        ("I'm leaving, only call me if anything urgent comes up", "standing_order"),
        ("I'm going into a meeting, call me only for emergencies", "standing_order"),
        ("don't call me unless it's urgent", "standing_order"),
        ("Only bug me if the server is down", "standing_order"),
        ("I have a call at 3", "nothing"),
        ("I'm on a call for an hour", "nothing"),
        ("I missed a call earlier", "nothing"),
        ("call me", "call_me_now"),
        ("Jarvis, call me now", "call_me_now"),
        ("call the dentist", "call_business"),
        ("ring my accountant", "call_business"),
        ("good morning", "nothing"),
    ]
    for phrase, expected in cases:
        assert classify_call_intent(phrase) == expected, f"failed for: {phrase}"

    state = StandingOrderState(cooldown_seconds=600.0)
    ack = state.arm("I'm going into a meeting, call me only for emergencies")
    assert "meeting" in ack.lower()
    assert state.can_ring_urgent(now=100.0) is True
    state.record_ring(now=100.0)
    assert state.can_ring_urgent(now=200.0) is False
    assert state.can_ring_urgent(now=750.0) is True


def test_speakable_busy_opener_and_delivery_dedup():
    assert to_speakable("Invoice is $1,500; call +1 (555) 123-4567.") == "Invoice is 1,500 dollars; call 555 123 4567."
    script = busy_opener_script("Client signed", ["PO received", "Kickoff Monday"], is_busy=True)
    assert "Terribly sorry to interrupt" in script
    assert "Client signed" in script

    tracker = CallDeliveryTracker()
    assert tracker.claim("card-1") is True
    assert tracker.claim("card-1") is False
    assert tracker.was_delivered("card-1") is True


def test_http_security_middleware_and_model_endpoints():
    app = FastAPI()
    app.middleware("http")(localhost_security_middleware)

    async def fake_status():
        return {"status": "running", "gemini_configured": True, "groq_configured": False, "live_model": "gemini-3.8-live"}

    app.include_router(create_health_router(fake_status))
    client = TestClient(app)

    r = client.get("/model")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"

    bad_host = client.get("/model", headers={"Host": "evil.example.com"})
    assert bad_host.status_code == 403

    bad_origin = client.post("/model", headers={"Origin": "https://evil.example.com"}, json={"model": "opus 5"})
    assert bad_origin.status_code == 403

    bad_swap = client.post("/model", json={"model": "opus 6"})
    assert bad_swap.status_code == 400

    good_swap = client.post("/model", json={"model": "opus 5.5"})
    assert good_swap.status_code == 200 and good_swap.json()["chip"] == "OPUS 5.5"
    client.post("/model", json={"model": "reset"})
