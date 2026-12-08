import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import timedelta

from jobradar.config import DEFAULT_COMPANIES_PATH
from jobradar.pipeline.run import run

logger = logging.getLogger("jobradar.worker")

# shortcut: one fixed interval for all sources; switch to APScheduler when sources
# need different schedules or cron-style times.
INTERVAL = timedelta(hours=6)


async def run_forever(
    run_once: Callable[[], Awaitable[object]],
    interval: timedelta = INTERVAL,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Run now, then every `interval` from each run's start. Runs never overlap."""
    while True:
        started = clock()
        try:
            await run_once()
        # a failed run must not kill the worker; CancelledError is not an Exception
        except Exception:
            logger.exception("pipeline run failed")
        await sleep(max(0.0, started + interval.total_seconds() - clock()))


async def _run_all() -> None:
    for s in await run("all", DEFAULT_COMPANIES_PATH):
        logger.info(
            "source=%s status=%s fetched=%d inserted=%d filtered=%d classified=%d errors=%d",
            s.source,
            s.status,
            s.fetched,
            s.inserted,
            s.filtered,
            s.classified,
            s.errors,
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(run_forever(_run_all))


if __name__ == "__main__":
    main()
