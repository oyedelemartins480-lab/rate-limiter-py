"""Works with any WSGI app: Flask, Django or your own."""
from __future__ import annotations

import json
import math
from collections.abc import Callable

from .limiters import Limiter


def by_address(environ: dict) -> str:
    """Behind a proxy this is the proxy. Pass your own function that reads a header
    your proxy sets. Never trust X-Forwarded-For blindly: callers can write anything in it."""
    return environ.get("REMOTE_ADDR", "")


class RateLimitMiddleware:
    def __init__(self, app, limiter: Limiter, key: Callable[[dict], str] = by_address):
        self.app, self.limiter, self.key = app, limiter, key

    def __call__(self, environ, start_response):
        decision = self.limiter.check(self.key(environ))
        headers = [("X-RateLimit-Limit", str(self.limiter.limit)), ("X-RateLimit-Remaining", str(decision.remaining))]
        if decision:
            def add_headers(status, existing, exc_info=None):
                return start_response(status, [*existing, *headers], exc_info)
            return self.app(environ, add_headers)

        wait = max(1, math.ceil(decision.retry_after))
        body = json.dumps({"error": "Too many requests", "retry_after": wait}).encode()
        start_response("429 Too Many Requests", [("Content-Type", "application/json"), ("Content-Length", str(len(body))),
                                                 ("Retry-After", str(wait)), *headers])
        return [body]
