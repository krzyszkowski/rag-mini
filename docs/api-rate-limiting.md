# API rate limiting

## Limits

Public API clients get 100 requests per minute per API key. Internal services are exempt but should still use retries with backoff.

When the limit is exceeded, the API returns HTTP `429 Too Many Requests` with a `Retry-After` header in seconds.

## How it works

The gateway uses a sliding window counter stored in Redis, keyed by API key. If Redis is unavailable, the gateway fails open: requests are allowed, and an alert fires, so an outage of Redis does not take down the API.

## Client guidance

- Respect `Retry-After`; do not retry immediately.
- Use exponential backoff with jitter: 1 s, 2 s, 4 s, plus a random 0–500 ms.
- Batch requests where the API supports it.

## Raising a limit

Customers can request a higher limit through support. Limits above 1000 requests per minute need approval from the platform team, because they affect shared Redis capacity.
