<p align="center"><img src="assets/banner.svg" alt="rate-limiter-py" width="100%"></p>

[![CI](https://github.com/oyedelemartins480-lab/rate-limiter-py/actions/workflows/ci.yml/badge.svg)](https://github.com/oyedelemartins480-lab/rate-limiter-py/actions/workflows/ci.yml) ![Python 3.10+](https://img.shields.io/badge/Python%203.10%2B-60a5fa?style=flat&labelColor=0e131b) ![zero dependencies](https://img.shields.io/badge/zero%20dependencies-60a5fa?style=flat&labelColor=0e131b) ![thread safe](https://img.shields.io/badge/thread%20safe-60a5fa?style=flat&labelColor=0e131b) [![MIT](https://img.shields.io/badge/licence-MIT-8b98a9?style=flat)](LICENSE)

"100 requests a minute" sounds like one rule. There are at least four ways to count it, and they disagree about who gets in. Here is the same traffic through each one, with a limit of 10 per 10 seconds:

<p align="center"><img src="assets/comparison.svg" alt="Requests over time through four limiters. The fixed window lets twenty through around the ten second mark." width="100%"></p>

```console
$ python examples/scenario.py
                 let through  most in any 10s (limit 10)
Fixed window     30           20
Sliding log      20           10
Sliding counter  25           18
Token bucket     27           19
```

The first limiter allowed twice its limit. The traffic was timed around the moment its counter reset, which is exactly what a misbehaving client does by accident or on purpose.

## Which one should I use?

| | How it counts | Memory per caller | Good for |
| --- | --- | --- | --- |
| `FixedWindow` | A counter that resets on the clock | 1 number | Rough limits |
| `SlidingLog` | The time of every request | Up to `limit` times | Small limits that must be exact, like logins |
| `SlidingCounter` | This window plus a fading share of the last | 2 numbers | **A good default for an API** |
| `TokenBucket` | Tokens that refill steadily | 2 numbers | Apps that load many things at once, then go quiet |

**Only `SlidingLog` never goes over.** The other two are worth understanding:

- `SlidingCounter` blocks the second burst, then loosens too early. It assumes the last window's requests were spread out evenly, and here they all came at the very end. With steady traffic it stays close to the limit.
- `TokenBucket` goes over by design: it allows a full burst *and* keeps refilling. Choose it when short bursts are normal and the long-run rate is what matters.

## Use it

```bash
pip install git+https://github.com/oyedelemartins480-lab/rate-limiter-py
```

```python
from ratelimiter import SlidingCounter

limiter = SlidingCounter(limit=100, period=60)

decision = limiter.check("user:42")
if not decision:
    print(f"Try again in {decision.retry_after:.0f} seconds")
```

On a whole web app, Flask, Django or any other WSGI:

```python
from ratelimiter import RateLimitMiddleware, TokenBucket

app.wsgi_app = RateLimitMiddleware(app.wsgi_app, TokenBucket(60, 60))
```

Refused requests get `429` with a `Retry-After` header, so a polite client knows when to come back.

## Details that matter

- **`retry_after` is tested for honesty.** Waiting that long always works, and waiting 90% of it never does.
- **Old callers are forgotten.** Without that, a limiter keeps a record of every address that ever visited.
- **Time goes in from outside.** Tests move a fake clock, so the suite finishes in a moment and never flakes.
- **The clock is `time.monotonic`**, which doesn't jump when the computer corrects its time.

## The limit of these limiters

State lives in one process. If your site runs four workers, each counts separately and the real limit is four times higher. For shared counting, keep the same algorithm and move the numbers into Redis, with the read and the write in one Lua script.

## Licence

MIT. See [LICENSE](LICENSE).

---

Built by [Martins Oyedele](https://wmars.live) in Lagos, Nigeria.
