"""API security middleware: sliding-window rate limiter, CSP headers, and upload limits."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import Request, Response, UploadFile
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from fpk_core.security import PayloadTooLargeError


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter per client IP."""

    def __init__(self, limit_per_window: int = 60, window_seconds: int = 60) -> None:
        self.limit = limit_per_window
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def allow(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[client_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SecurityHeadersAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Apply strict security headers and per-IP sliding-window rate limiting."""

    def __init__(self, app: ASGIApp, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Rate-limit API endpoints (skip preflight OPTIONS and health checks if desired;
        # still rate-limit all /api/v1 routes except OPTIONS so tests can assert 429 cleanly).
        if request.method != "OPTIONS" and request.url.path.startswith("/api/"):
            client_ip = get_client_ip(request)
            allowed, retry_after = self.limiter.allow(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Retry shortly."},
                    headers={"Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if "Content-Security-Policy" not in response.headers:
            if response.headers.get("content-type", "").startswith("text/html"):
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none';"
                )
            else:
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; frame-ancestors 'none';"
                )
        return response


async def read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded file safely in chunks, aborting with PayloadTooLargeError > max_bytes."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded SARIF exceeds maximum allowed size of {max_bytes} bytes."
            )
        chunks.append(chunk)
    return b"".join(chunks)


def resolve_approved_workspace(
    workspace_key: str, base_benchmark_dir: Path, base_workspace_root: Path
) -> tuple[Path, str]:
    """Resolve an approved workspace identifier without arbitrary server filesystem access."""
    mapping: dict[str, tuple[Path, str]] = {
        "benchmarks": (base_benchmark_dir, "examples/benchmarks"),
        "default": (base_workspace_root, base_workspace_root.name or "workspace"),
    }
    if workspace_key not in mapping:
        raise ValueError(
            "Unknown workspace_key. Choose one of the approved workspaces: benchmarks, default."
        )
    target, label = mapping[workspace_key]
    if not target.is_dir():
        raise ValueError(f"Approved workspace {label!r} is unavailable.")
    return target, label
