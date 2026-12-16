import random
from threading import Thread

import pytest

from ratelimiter import FixedWindow, RateLimitMiddleware, SlidingCounter, SlidingLog, TokenBucket

ALL = [FixedWindow, SlidingLog, SlidingCounter, TokenBucket]


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.mark.parametrize("kind", ALL)
def test_allows_the_limit_then_refuses(kind, clock):
    limiter = kind(3, 10, clock)
    assert [limiter.check("a").remaining for _ in range(3)] == [2, 1, 0]
    refused = limiter.check("a")
    assert not refused and refused.retry_after > 0


@pytest.mark.parametrize("kind", ALL)
def test_callers_do_not_affect_each_other(kind, clock):
    limiter = kind(1, 10, clock)
    assert limiter.check("a") and limiter.check("b") and not limiter.check("a")


@pytest.mark.parametrize("kind", ALL)
def test_retry_after_is_honest(kind, clock):
    """Waiting as long as we're told must work, and waiting much less must not."""
    rng = random.Random(2)
    limiter = kind(5, 10, clock)
    tested = 0
    for _ in range(400):
        decision = limiter.check("a")
        if decision:
            clock.now += rng.random()
        else:
            start = clock.now
            clock.now = start + decision.retry_after * 0.9
            assert not limiter.check("a")
            clock.now = start + decision.retry_after + 1e-6
            assert limiter.check("a")
            tested += 1
    assert tested > 10


@pytest.mark.parametrize("kind, allowed", [(FixedWindow, 20), (SlidingLog, 10), (SlidingCounter, 10)])
def test_burst_across_a_window_edge(kind, allowed, clock):
    limiter = kind(10, 10, clock)
    clock.now = 109.99
    first = sum(bool(limiter.check()) for _ in range(10))
    clock.now = 110.01
    assert first + sum(bool(limiter.check()) for _ in range(10)) == allowed


def test_sliding_log_never_breaks_the_limit(clock):
    rng, limiter, ok = random.Random(1), SlidingLog(5, 10, clock), []
    for _ in range(2000):
        clock.now += rng.random()
        if limiter.check():
            ok.append(clock.now)
    assert max(sum(1 for u in ok if t <= u < t + 10) for t in ok) == 5


def test_token_bucket_refills_steadily_and_never_overflows(clock):
    limiter = TokenBucket(10, 10, clock)
    for _ in range(10):
        limiter.check()
    clock.now += 3
    assert [bool(limiter.check()) for _ in range(4)] == [True, True, True, False]
    clock.now += 1000
    assert sum(bool(limiter.check()) for _ in range(50)) == 10


@pytest.mark.parametrize("kind", ALL)
def test_quiet_callers_are_forgotten(kind, clock):
    limiter = kind(5, 10, clock)
    for i in range(1000):
        limiter.check(str(i))
    clock.now += 30
    limiter.check("new")
    assert len(limiter._state) == 1


@pytest.mark.parametrize("kind", ALL)
def test_threads_cannot_sneak_past(kind, clock):
    limiter, results = kind(50, 10, clock), []
    threads = [Thread(target=lambda: results.extend(bool(limiter.check()) for _ in range(40))) for _ in range(10)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert sum(results) == 50


def test_bad_settings():
    for args in ((0, 1), (1, 0)):
        with pytest.raises(ValueError):
            TokenBucket(*args)


def test_middleware(clock):
    def app(environ, start_response):
        start_response("200 OK", [("X-App", "1")])
        return [b"hi"]

    wrapped, seen = RateLimitMiddleware(app, TokenBucket(1, 60, clock)), []
    call = lambda: wrapped({"REMOTE_ADDR": "1.1.1.1"}, lambda s, h, e=None: seen.append((s, dict(h))))
    assert call() == [b"hi"]
    assert b"Too many requests" in call()[0]
    assert seen[0] == ("200 OK", {"X-App": "1", "X-RateLimit-Limit": "1", "X-RateLimit-Remaining": "0"})
    assert seen[1][0].startswith("429") and seen[1][1]["Retry-After"] == "60"
