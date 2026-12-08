import asyncio
import logging
from datetime import timedelta

import pytest

from jobradar.worker import run_forever

INTERVAL = timedelta(seconds=100)


class Harness:
    """Fake clock and sleep. Sleeping advances the clock; the Nth sleep cancels the loop."""

    def __init__(
        self, durations: list[float], stop_after: int, fail_on: set[int] | None = None
    ) -> None:
        self.now = 0.0
        self.durations = durations
        self.stop_after = stop_after
        self.fail_on = fail_on or set()
        self.sleeps: list[float] = []
        self.events: list[str] = []
        self.running = 0
        self.max_running = 0
        self.runs = 0

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.events.append("sleep")
        self.sleeps.append(seconds)
        if len(self.sleeps) >= self.stop_after:
            raise asyncio.CancelledError
        self.now += seconds

    async def run_once(self) -> None:
        i = self.runs
        self.runs += 1
        self.events.append("run")
        self.running += 1
        self.max_running = max(self.max_running, self.running)
        try:
            await asyncio.sleep(0)
            self.now += self.durations[i]
            if i in self.fail_on:
                raise RuntimeError("boom")
        finally:
            self.running -= 1

    async def go(self) -> None:
        with pytest.raises(asyncio.CancelledError):
            await run_forever(self.run_once, INTERVAL, clock=self.clock, sleep=self.sleep)


async def test_runs_first_then_sleeps_interval_minus_duration() -> None:
    h = Harness([30, 40], stop_after=2)
    await h.go()
    assert h.events == ["run", "sleep", "run", "sleep"]
    assert h.sleeps == [70, 60]


async def test_overlong_run_sleeps_zero_and_does_not_burst() -> None:
    h = Harness([250, 10], stop_after=2)
    await h.go()
    assert h.sleeps == [0, 90]
    assert h.runs == 2


async def test_exception_is_logged_and_loop_continues(caplog: pytest.LogCaptureFixture) -> None:
    h = Harness([10, 10, 10], stop_after=3, fail_on={0})
    with caplog.at_level(logging.ERROR, logger="jobradar.worker"):
        await h.go()
    assert h.runs == 3
    assert any(r.exc_info and "boom" in str(r.exc_info[1]) for r in caplog.records)


async def test_runs_never_overlap() -> None:
    h = Harness([10, 200, 10, 10], stop_after=4, fail_on={1})
    await h.go()
    assert h.runs == 4
    assert h.max_running == 1
