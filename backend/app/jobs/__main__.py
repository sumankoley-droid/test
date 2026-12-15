"""Run background jobs.

python -m app.jobs                  # scheduler loop (one process per deployment)
python -m app.jobs --once           # run every job once, then exit (for cron)
python -m app.jobs --once --job deliver-messages
"""

import argparse
import logging
import time

from app.core.clock import utcnow
from app.core.config import settings
from app.jobs.registry import Job, load_jobs, run_job


def run_forever(selected: list[Job]) -> None:
    logging.info(
        "Scheduler started with %d jobs: %s", len(selected), ", ".join(j.name for j in selected)
    )
    last_run: dict[str, float] = {}
    while True:
        now = utcnow()
        for j in selected:
            due = (
                j.name not in last_run
                or time.monotonic() - last_run[j.name] >= j.every.total_seconds()
            )
            if due:
                run_job(j, now)
                last_run[j.name] = time.monotonic()
        time.sleep(settings.scheduler_interval_seconds)


def main() -> int:
    parser = argparse.ArgumentParser(description="TutorNest background jobs")
    parser.add_argument("--once", action="store_true", help="run jobs once and exit")
    parser.add_argument("--job", action="append", help="only this job (repeatable)")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    jobs = load_jobs()
    selected = [jobs[name] for name in args.job] if args.job else list(jobs.values())

    if args.once:
        results = [run_job(j, utcnow()) for j in selected]
        return 0 if all(results) else 1

    run_forever(selected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
