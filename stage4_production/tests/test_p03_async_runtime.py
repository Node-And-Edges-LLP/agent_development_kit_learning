import asyncio
import time

import pytest
from prodkit.aruntime import (
    Overloaded,
    PoolClosed,
    ToolOutcome,
    WorkPool,
    hedged,
    run_parallel,
    run_tool,
)
from prodkit.testing import PermanentError, TransientError

pytestmark = pytest.mark.p3


def add(a, b):
    return a + b


async def aadd(a, b):
    await asyncio.sleep(0)
    return a + b


def boom():
    raise PermanentError("bad input")


# ---------------------------------------------------------------- run_tool
def test_run_tool_sync_and_async():
    out = asyncio.run(run_tool(add, {"a": 1, "b": 2}, call_id="c1"))
    assert isinstance(out, ToolOutcome)
    assert (out.call_id, out.name, out.output, out.is_error) == ("c1", "add", 3, False)
    assert out.duration >= 0
    out = asyncio.run(run_tool(aadd, {"a": 2, "b": 2}, name="plus"))
    assert (out.name, out.output, out.is_error) == ("plus", 4, False)


def test_sync_tool_runs_off_the_event_loop():
    loop_threads = []

    async def main():
        import threading
        loop_threads.append(threading.get_ident())
        return await run_tool(lambda: threading.get_ident())

    out = asyncio.run(main())
    assert out.output != loop_threads[0]


def test_run_tool_errors_are_data():
    out = asyncio.run(run_tool(boom))
    assert out.is_error and out.output == "error: PermanentError: bad input"


# ---------------------------------------------------------------- run_parallel
def test_parallel_keeps_input_order_and_isolates_failures():
    async def slow(x, delay):
        await asyncio.sleep(delay)
        return x

    calls = [{"id": "a", "name": "slow", "arguments": {"x": 1, "delay": 0.03}},
             {"id": "b", "name": "boom", "arguments": {}},
             {"id": "c", "name": "slow", "arguments": {"x": 3, "delay": 0.0}},
             {"id": "d", "name": "missing", "arguments": {}}]
    outs = asyncio.run(run_parallel(calls, {"slow": slow, "boom": boom}))
    assert [o.call_id for o in outs] == ["a", "b", "c", "d"]
    assert [o.output for o in outs][0::2] == [1, 3]
    assert outs[1].is_error and outs[3].is_error and outs[3].output.startswith("error: unknown tool")


def test_parallel_respects_max_concurrency():
    live = {"now": 0, "peak": 0}

    async def work(i):
        live["now"] += 1
        live["peak"] = max(live["peak"], live["now"])
        await asyncio.sleep(0.01)
        live["now"] -= 1
        return i

    calls = [{"id": str(i), "name": "work", "arguments": {"i": i}} for i in range(10)]
    start = time.perf_counter()
    outs = asyncio.run(run_parallel(calls, {"work": work}, max_concurrency=3))
    assert [o.output for o in outs] == list(range(10))
    assert live["peak"] == 3                       # bounded AND actually parallel
    assert time.perf_counter() - start < 0.5
    with pytest.raises(ValueError):
        asyncio.run(run_parallel(calls, {"work": work}, max_concurrency=0))


def test_per_call_timeout():
    async def hang():
        await asyncio.sleep(5)

    calls = [{"id": "h", "name": "hang", "arguments": {}},
             {"id": "f", "name": "add", "arguments": {"a": 1, "b": 1}}]
    start = time.perf_counter()
    outs = asyncio.run(run_parallel(calls, {"hang": hang, "add": add}, timeout=0.02))
    assert time.perf_counter() - start < 1
    assert outs[0].is_error and "timeout" in outs[0].output
    assert outs[1].output == 2


# ---------------------------------------------------------------- WorkPool
def test_workpool_processes_everything_and_collects_errors():
    async def handler(x):
        await asyncio.sleep(0)
        if x % 3 == 0:
            raise ValueError(f"bad {x}")
        return x * 10

    async def main():
        async with WorkPool(handler, workers=2, maxsize=2) as pool:
            for i in range(1, 8):
                await pool.submit(i)
            await pool.drain()
            return pool

    pool = asyncio.run(main())
    assert sorted(pool.results) == [(1, 10), (2, 20), (4, 40), (5, 50), (7, 70)]
    assert sorted(item for item, _ in pool.errors) == [3, 6]
    assert all(isinstance(e, ValueError) for _, e in pool.errors)


def test_workpool_requires_context():
    async def handler(x):
        return x

    async def main():
        pool = WorkPool(handler)
        with pytest.raises(PoolClosed):
            pool.try_submit(1)
        async with pool:
            await pool.submit(1)
        with pytest.raises(PoolClosed):
            await pool.submit(2)
        return pool

    assert asyncio.run(main()).results == [(1, 1)]


# ---------------------------------------------------------------- hedged requests
def test_hedge_not_needed_when_primary_is_fast():
    started = []

    def attempt(name, delay):
        async def run():
            started.append(name)
            await asyncio.sleep(delay)
            return name
        return run

    assert asyncio.run(hedged([attempt("primary", 0), attempt("backup", 0)], hedge_after=0.5)) \
        == "primary"
    assert started == ["primary"]


def test_hedge_wins_against_slow_primary_and_cancels_it():
    cleaned = []

    async def slow():
        try:
            await asyncio.sleep(5)
            return "slow"
        finally:
            cleaned.append("slow")

    async def fast():
        return "fast"

    start = time.perf_counter()
    assert asyncio.run(hedged([slow, fast], hedge_after=0.01)) == "fast"
    assert cleaned == ["slow"] and time.perf_counter() - start < 1


# --------------------------------------------------------------- failure simulation
def test_cancelling_run_parallel_cancels_in_flight_tools():
    cleaned = []

    async def hang(i):
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.append(i)

    async def main():
        calls = [{"id": str(i), "name": "hang", "arguments": {"i": i}} for i in range(3)]
        task = asyncio.create_task(run_parallel(calls, {"hang": hang}))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(main())
    assert sorted(cleaned) == [0, 1, 2]


def test_overload_backpressure_and_load_shedding():
    gate, started = asyncio.Event(), asyncio.Event()

    async def handler(x):
        started.set()
        await gate.wait()
        return x

    async def main():
        async with WorkPool(handler, workers=1, maxsize=2) as pool:
            await pool.submit("a")
            await started.wait()                   # worker is busy with "a"
            await pool.submit("b")
            pool.try_submit("c")                   # queue now full (2)
            with pytest.raises(Overloaded):
                pool.try_submit("d")               # shed
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(pool.submit("e"), 0.02)   # backpressure: blocks
            gate.set()
        return pool

    pool = asyncio.run(main())                     # normal exit drains the queue
    assert sorted(item for item, _ in pool.results) == ["a", "b", "c"]


def test_hedged_failures_start_next_attempt_and_last_error_wins():
    calls = []

    def failing(name, exc):
        async def run():
            calls.append(name)
            raise exc
        return run

    async def ok():
        calls.append("ok")
        return "recovered"

    start = time.perf_counter()
    assert asyncio.run(hedged([failing("p", TransientError("503")), ok], hedge_after=5)) == "recovered"
    assert calls == ["p", "ok"] and time.perf_counter() - start < 1   # didn't wait 5 s for the timer
    with pytest.raises(PermanentError, match="second"):
        asyncio.run(hedged([failing("a", TransientError("first")),
                            failing("b", PermanentError("second"))], hedge_after=0.01))
    with pytest.raises(ValueError):
        asyncio.run(hedged([], hedge_after=0.1))


class Boom(Exception):
    pass


def test_workpool_exception_exit_stops_workers_without_draining():
    processed = []

    async def handler(x):
        await asyncio.sleep(0.01)
        processed.append(x)

    async def main():
        with pytest.raises(Boom):
            async with WorkPool(handler, workers=1, maxsize=10) as pool:
                for i in range(10):
                    pool.try_submit(i)
                raise Boom("caller failed")
        leftovers = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        return leftovers

    assert asyncio.run(main()) == []
    assert len(processed) < 10
