"""The same traffic through all four. Limit: 10 requests per 10 seconds."""
from ratelimiter import FixedWindow, SlidingCounter, SlidingLog, TokenBucket

LIMIT, PERIOD = 10, 10
# 10 requests just before a window ends, 10 just after, then one every half second
TRAFFIC = [9 + i * 0.09 for i in range(10)] + [10.05 + i * 0.09 for i in range(10)] + [12 + i * 0.5 for i in range(30)]
LIMITERS = {"Fixed window": FixedWindow, "Sliding log": SlidingLog, "Sliding counter": SlidingCounter, "Token bucket": TokenBucket}


def run():
    now = [0.0]
    for name, kind in LIMITERS.items():
        now[0] = 0.0
        limiter = kind(LIMIT, PERIOD, clock=lambda: now[0])
        results = []
        for t in TRAFFIC:
            now[0] = t
            results.append((t, limiter.check("ada").allowed))
        yield name, results


if __name__ == "__main__":
    print(f"{'':<17}{'let through':<13}most in any {PERIOD}s (limit {LIMIT})")
    for name, results in run():
        ok = [t for t, allowed in results if allowed]
        worst = max(sum(1 for u in ok if t <= u < t + PERIOD) for t in ok)
        print(f"{name:<17}{len(ok):<13}{worst}")
