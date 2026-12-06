import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Local rate limiter; use Redis/API-gateway limiting for multi-replica deployment."""

    def __init__(self, app, requests: int, window_seconds: int):
        super().__init__(app)
        self.requests = requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in {"/health/live", "/health/ready", "/metrics"}:
            return await call_next(request)
        key = request.client.host if request.client else "unknown"
        authorization = request.headers.get("authorization", "")
        if authorization:
            key = f"{key}:{hash(authorization)}"
        now = time.monotonic()
        with self._lock:
            queue = self._hits[key]
            while queue and now - queue[0] >= self.window_seconds:
                queue.popleft()
            if len(queue) >= self.requests:
                return JSONResponse(
                    status_code=429,
                    content={
                        "code": "rate_limit_exceeded",
                        "message": "Rate limit exceeded; retry after the current window expires",
                        "details": {"limit": self.requests, "window_seconds": self.window_seconds},
                    },
                    headers={"Retry-After": str(self.window_seconds)},
                )
            queue.append(now)
            remaining = self.requests - len(queue)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
