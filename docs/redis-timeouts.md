# Redis timeouts

## Symptoms

Clients report `TimeoutException` or "Timeout performing GET" errors. Latency spikes appear in dashboards, often in bursts rather than constantly.

## Common causes

### Slow commands

Commands like `KEYS *`, large `SMEMBERS`, or `LRANGE 0 -1` on big lists block the single Redis thread. Every other client waits while they run. Check with `SLOWLOG GET 20`.

### Thread pool starvation in the client

In .NET with StackExchange.Redis, timeouts often come from the application, not Redis. If the thread pool is starved (too many blocking calls, `.Result` on async code), responses arrive but nobody processes them in time. The timeout message shows `IOCP` and `WORKER` thread counts; a high `Busy` vs `Min` ratio points to this.

### Network and bandwidth

Large values (over 100 KB) or many parallel requests can saturate the network between app and Redis. Check value sizes and the `mgr` and `in`/`out` counters in the error message.

### Memory pressure and eviction

When Redis reaches `maxmemory`, it evicts keys or rejects writes depending on `maxmemory-policy`. Swapping on the host makes everything slow.

## Fixes

- Replace `KEYS` with `SCAN`.
- Raise the minimum thread pool size (`ThreadPool.SetMinThreads`) and remove sync-over-async calls.
- Split large values or compress them.
- Increase `syncTimeout` only as a last resort; it hides the cause.
