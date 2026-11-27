"""Live end-to-end preflight harness for SPARK Core (HTTP + security checks)."""

from __future__ import annotations

import argparse
import sys
import httpx


def run_preflight(base_url: str = "http://127.0.0.1:8000") -> int:
    passed = 0
    failed = 0
    warned = 0

    def record(ok: bool, label: str, detail: str = "", warn_only: bool = False) -> None:
        nonlocal passed, failed, warned
        if ok:
            passed += 1
            print(f"[PASS] {label}" + (f" ({detail})" if detail else ""))
        elif warn_only:
            warned += 1
            print(f"[WARN] {label}" + (f" ({detail})" if detail else ""))
        else:
            failed += 1
            print(f"[FAIL] {label}" + (f" ({detail})" if detail else ""))

    with httpx.Client(timeout=4.0) as client:
        try:
            r = client.get(f"{base_url}/status")
            record(r.status_code == 200 and r.json().get("status") == "running", "GET /status", f"HTTP {r.status_code}")
            record(r.headers.get("x-content-type-options") == "nosniff", "Security header nosniff")
            record(r.headers.get("x-frame-options") == "DENY", "Security header X-Frame-Options: DENY")
        except Exception as exc:
            record(False, "GET /status", str(exc))
            print(f"Summary: {passed} pass, {failed} fail, {warned} warn")
            return 1

        for path in ("/health/details", "/providers/health", "/model"):
            try:
                r = client.get(f"{base_url}{path}")
                record(r.status_code == 200, f"GET {path}", f"HTTP {r.status_code}")
            except Exception as exc:
                record(False, f"GET {path}", str(exc))

        # Foreign Host header must be refused (403)
        try:
            r = client.get(f"{base_url}/status", headers={"Host": "evil.example.com"})
            record(r.status_code == 403, "Foreign Host rejected", f"HTTP {r.status_code}")
        except Exception as exc:
            record(False, "Foreign Host rejected", str(exc))

        # Foreign Origin POST must be refused (403)
        try:
            r = client.post(f"{base_url}/model", headers={"Origin": "https://evil.example.com"}, json={"model": "opus 5"})
            record(r.status_code == 403, "Foreign Origin POST rejected", f"HTTP {r.status_code}")
        except Exception as exc:
            record(False, "Foreign Origin POST rejected", str(exc))

        # Sensitive files must never be served
        for secret_path in ("/backend/.env", "/.env", "/config.json"):
            r = client.get(f"{base_url}{secret_path}")
            record(r.status_code in (403, 404), f"Secret path blocked: {secret_path}", f"HTTP {r.status_code}")

    print(f"Summary: {passed} pass, {failed} fail, {warned} warn")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    sys.exit(run_preflight(args.url))
