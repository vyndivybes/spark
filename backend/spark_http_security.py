"""Localhost-only Host/Origin guard and browser security headers for FastAPI."""

from __future__ import annotations

from urllib.parse import urlparse
from fastapi import Request
from fastapi.responses import JSONResponse

ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "[::1]", "testserver"})
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def _host_without_port(host_header: str) -> str:
    raw = (host_header or "").strip().lower()
    if raw.startswith("["):
        end = raw.find("]")
        return raw[: end + 1] if end != -1 else raw
    return raw.split(":", 1)[0]


def is_allowed_host(host_header: str) -> bool:
    return _host_without_port(host_header) in ALLOWED_HOSTS


def is_allowed_origin(origin_header: str) -> bool:
    if not origin_header or origin_header == "null":
        return True
    parsed = urlparse(origin_header)
    return (parsed.hostname or "").lower() in {"localhost", "127.0.0.1", "::1"}


async def localhost_security_middleware(request: Request, call_next):
    host = request.headers.get("host", "")
    if host and not is_allowed_host(host):
        return JSONResponse({"detail": "Foreign Host header rejected."}, status_code=403)

    if request.method in MUTATING_METHODS:
        origin = request.headers.get("origin", "")
        if origin and not is_allowed_origin(origin):
            return JSONResponse({"detail": "Foreign Origin rejected."}, status_code=403)

    response = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    return response
