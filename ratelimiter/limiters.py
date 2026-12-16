"""
Each limiter answers one question: may this caller do one more thing right now?
They share an interface, so you can swap one for another.
"""
from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int       # how many more would be allowed right now
    retry_after: float   # seconds to wait before trying again, 0 if allowed

    def __bool__(self) -> bool:
        return self.allowed


class Limiter:
    """`limit` requests per `period` seconds, counted separately for each key."""

    def __init__(self, limit: int, period: float, clock: Callable[[], float] = time.monotonic):
        if limit < 1 or period <= 0:
            raise ValueError("limit must be at least 1 and period must be positive")
        self.limit, self.period, self.clock = limit, period, clock
        self._state: dict[str, object] = {}
        self._lock = Lock()
        self._next_sweep = clock() + period

    def check(self, key: str = "") -> Decision:
        with self._lock:
            now = self.clock()
            if now >= self._next_sweep:
                # Forget callers who have gone quiet, or memory would grow for ever.
                self._state = {k: s for k, s in self._state.items() if not self._idle(s, now)}
                self._next_sweep = now + self.period
            return self._check(key, now)

    def _check(self, key: str, now: float) -> Decision:
        raise NotImplementedError

    def _idle(self, state, now: float) -> bool:
        raise NotImplementedError


class FixedWindow(Limiter):
    """Count requests per clock window. Simple, and wrong at the edges: a caller can
    use a full limit at 0:59 and another at 1:01."""

    def _check(self, key, now):
        window = math.floor(now / self.period)
        start, count = self._state.get(key, (window, 0))
        if start != window:
            count = 0
        if count >= self.limit:
            return Decision(False, 0, (window + 1) * self.period - now)
        self._state[key] = (window, count + 1)
        return Decision(True, self.limit - count - 1, 0)

    def _idle(self, state, now):
        return state[0] != math.floor(now / self.period)


class SlidingLog(Limiter):
    """Remember the time of every request. Exact, and it stores up to `limit`
    timestamps per caller."""

    def _check(self, key, now):
        log = self._state.setdefault(key, deque())
        while log and log[0] <= now - self.period:
            log.popleft()
        if len(log) >= self.limit:
            return Decision(False, 0, log[0] + self.period - now)
        log.append(now)
        return Decision(True, self.limit - len(log), 0)

    def _idle(self, state, now):
        return not state or state[-1] <= now - self.period


class SlidingCounter(Limiter):
    """Two counters, blended. A quarter of the way into this window, three quarters
    of the last one still counts. Needs only two numbers per caller, but it assumes the
    last window's requests were spread evenly, so a burst at its end is undercounted."""

    def _check(self, key, now):
        window = math.floor(now / self.period)
        start, previous, current = self._state.get(key, (window, 0, 0))
        if start == window - 1:
            previous, current = current, 0
        elif start != window:
            previous = current = 0
        passed = now / self.period - window
        used = previous * (1 - passed) + current
        if used + 1 > self.limit + 1e-9:
            self._state[key] = (window, previous, current)
            return Decision(False, 0, self._wait(previous, current, passed))
        self._state[key] = (window, previous, current + 1)
        return Decision(True, max(0, math.floor(self.limit - used - 1 + 1e-9)), 0)

    def _wait(self, previous, current, passed):
        room = self.limit - 1 - current
        if room >= 0 and previous:  # old requests fade until there is space for one more
            return max(0.0, (1 - room / previous - passed) * self.period)
        # This window is already full, so wait into the next one for it to fade.
        return (1 - passed + 1 / current) * self.period

    def _idle(self, state, now):
        return state[0] < math.floor(now / self.period) - 1


class TokenBucket(Limiter):
    """A bucket of tokens that refills steadily. Each request takes one. Allows a
    burst up to `limit`, then settles to the refill speed."""

    def _check(self, key, now):
        rate = self.limit / self.period
        tokens, last = self._state.get(key, (float(self.limit), now))
        tokens = min(self.limit, tokens + (now - last) * rate)
        if tokens < 1 - 1e-9:
            self._state[key] = (tokens, now)
            return Decision(False, 0, (1 - tokens) / rate)
        tokens -= 1
        self._state[key] = (tokens, now)
        return Decision(True, int(tokens + 1e-9), 0)

    def _idle(self, state, now):
        tokens, last = state
        return tokens + (now - last) * self.limit / self.period >= self.limit
