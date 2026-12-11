"""Job registry. A module registers a job with the @job decorator in its jobs.py:

    @job("exam-reminders", every_minutes=5)
    def send_exam_reminders(db: Session, now: datetime) -> None: ...

`now` is naive UTC. Jobs must be idempotent: the scheduler may run a job again after a restart,
so record what was done (e.g. a `reminder_sent_at` column) and skip it next time. The runner
commits after the job returns, or rolls back if it raises.

Run ONE scheduler process per deployment (python -m app.jobs), or call
`python -m app.jobs --once` from cron.
"""

import importlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.db.session import SessionLocal

logger = logging.getLogger("app.jobs")

JobFunc = Callable[[Session, datetime], None]

# Every module that defines jobs. Add yours here.
JOB_MODULES = (
    "app.modules.notifications.jobs",
    "app.modules.exams.jobs",
    "app.modules.classes.jobs",
    "app.modules.attendance.jobs",
    "app.modules.payments.jobs",
    "app.modules.certificates.jobs",
)


@dataclass(frozen=True)
class Job:
    name: str
    every: timedelta
    func: JobFunc


JOBS: dict[str, Job] = {}


def job(name: str, *, every_minutes: int) -> Callable[[JobFunc], JobFunc]:
    def register(func: JobFunc) -> JobFunc:
        JOBS[name] = Job(name=name, every=timedelta(minutes=every_minutes), func=func)
        return func

    return register


def load_jobs() -> dict[str, Job]:
    from app.db import models as _models  # noqa: F401  (all tables, for relationships)

    for module in JOB_MODULES:
        importlib.import_module(module)
    return JOBS


def run_job(job: Job, now: datetime, session_factory: sessionmaker[Session] = SessionLocal) -> bool:
    with session_factory() as db:
        try:
            job.func(db, now)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Job %s failed", job.name)
            return False
    return True
