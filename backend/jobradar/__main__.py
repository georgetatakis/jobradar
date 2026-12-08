import argparse
import asyncio
import logging
from pathlib import Path

from jobradar.config import DEFAULT_COMPANIES_PATH
from jobradar.db.models import RunStatus
from jobradar.pipeline.run import COLLECTORS, run

logger = logging.getLogger("jobradar")


def main() -> int:
    parser = argparse.ArgumentParser(prog="jobradar")
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="run the collection pipeline once")
    run_cmd.add_argument("--source", required=True, choices=[s.value for s in COLLECTORS] + ["all"])
    run_cmd.add_argument("--companies", type=Path, default=DEFAULT_COMPANIES_PATH)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    summaries = asyncio.run(run(args.source, args.companies))
    for s in summaries:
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
    return 1 if any(s.status == RunStatus.FAILED for s in summaries) else 0


if __name__ == "__main__":
    raise SystemExit(main())
