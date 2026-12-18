# S4-P03 · Async Runtime & Concurrency

**Implement:** `src/prodkit/aruntime.py` · **Tests:** `uv run pytest -m p3` · **Deepens:** S2-M3 (parallel tool calls)
**Concepts:** asynchronous execution (#3): async tools, parallel execution, cancellation, backpressure

## 🎯 Objectives
- Run a model's parallel tool calls concurrently, with bounded concurrency, per-call timeouts and isolated failures.
- Cancel work correctly, so in-flight tools are stopped and their cleanup still runs.
- Protect a service from overload with **backpressure** (wait) and **load shedding** (reject).
- Cut tail latency with hedged requests.

## 🧠 Theory
- Agents are **I/O-bound**: they spend their time waiting on models, HTTP and databases. `asyncio` lets one process wait on many things at once.
  Sync tools run in threads (`asyncio.to_thread`). ⚠️ A timed-out thread can't be killed; it keeps running. That is one reason code tools belong in a sandbox process.
- **Structured concurrency** ([Python docs](https://docs.python.org/3/library/asyncio-task.html)): `TaskGroup` and `asyncio.timeout()` (3.11+). When a child fails,
  its siblings are cancelled and errors surface as an `ExceptionGroup`. For tool calls we deliberately do the *opposite*: one failure becomes an error observation and the others continue.
- **Cancellation is cooperative.** `CancelledError` is raised at the next `await`. Never swallow it, because `finally` blocks are where cleanup happens.
- **Backpressure vs. shedding.** A bounded `asyncio.Queue(maxsize)` makes producers wait. `put_nowait` raises `QueueFull`, which lets you shed load fast instead of
  queueing forever. Google SRE: rejecting early beats timing out late ([Handling Overload](https://sre.google/sre-book/handling-overload/)).
- **Hedged requests** (Dean & Barroso, *The Tail at Scale*, CACM 2013): if the first attempt is slower than ~p95, send a second one and take whichever finishes first.
  This trades a little extra load for a much better tail. Only hedge idempotent calls (P05).

## 🛠️ Build
`run_tool` (sync or async, timeout → error outcome), `run_parallel` (input order, ≤ `max_concurrency` in flight), `WorkPool` (`submit`, `try_submit`, `drain`, graceful exit),
`hedged`. Hint: an `asyncio.Semaphore` for concurrency; an `asyncio.Queue(maxsize)` + N worker tasks for the pool.

## 🔌 Production integration
1. Make an async variant of your P01 harness that executes all tool calls of one model turn with `run_parallel`.
2. Put a `WorkPool` in front of your agent runner (P11 uses it). Map `Overloaded` to HTTP 429/503.
3. Hedge only read-only model or tool calls, and record in a trace attribute whether the hedge won.

## 💥 Failure drill
With S3-02's search tool: make one call hang forever and one raise. Check that the run finishes within the timeout with two error observations.
Then press Ctrl-C mid-run and check that every tool's `finally` logged its cleanup. Journal what leaked, if anything.

## 🔍 Compare with
`anyio`/Trio (structured concurrency), Ray/Celery for multi-process work (see P10), LangGraph's parallel node execution.

## 🤔 Reflect
1. Why should a tool-call batch *not* use TaskGroup's fail-fast semantics, while a multi-step plan maybe should?
2. A sync tool times out but keeps running in its thread. What could go wrong, and how does a process sandbox fix it?
3. How do you pick `max_concurrency` and the queue size? Which metrics (P09) tell you they're wrong?
