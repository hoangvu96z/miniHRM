"""Task worker: `uv run python -m app.worker`."""

import logging
import signal
import threading
import time
import uuid
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_sessionmaker
from app.errors import PipelineError
from app.models import Task
from app.modules import jobs, pipeline, scheduler, tasks
from app.registry import TASKS, load_features

log = logging.getLogger("worker")
_stop = threading.Event()


def _handle(db: Session, task: Task) -> None:
    company_id = task.company_id
    payload = task.payload
    final = task.attempts >= get_settings().task_max_attempts
    handlers: dict[str, Callable[[], None]] = {
        "process_cv": lambda: pipeline.process_cv(
            db, company_id, uuid.UUID(payload["cv_file_id"]), final_attempt=final
        ),
        "suggest_criteria": lambda: jobs.run_criteria_suggestion(
            db, company_id, uuid.UUID(payload["job_id"])
        ),
        "unzip": lambda: jobs.run_unzip(
            db, company_id, uuid.UUID(payload["job_id"]), payload["path"]
        ),
    }
    handler = handlers.get(task.type)
    if handler is not None:
        handler()
        return
    feature_handler = TASKS.get(task.type)
    if feature_handler is None:
        raise ValueError(f"unknown task type {task.type}")
    feature_handler(db, company_id, payload)


def run_one(db: Session) -> bool:
    """Claim and run one task. Returns False when the queue is empty."""
    task = tasks.claim(db)
    if task is None:
        return False
    task_id = task.id
    try:
        _handle(db, task)
        tasks.mark_done(db, task_id)
        db.commit()
    except Exception as exc:
        db.rollback()
        retryable = not isinstance(exc, PipelineError) or exc.retryable
        code = exc.code if isinstance(exc, PipelineError) else type(exc).__name__
        log.warning("task failed id=%s type=%s err=%s", task_id, task.type, code)
        if retryable:
            tasks.mark_retry_or_failed(db, task_id, code)
        else:
            t = db.get(Task, task_id)
            if t:
                t.status, t.last_error = "failed", code
        db.commit()
    return True


def _scheduler_loop() -> None:
    maker = get_sessionmaker()
    while not _stop.is_set():
        try:
            with maker() as db:
                scheduler.tick(db)
        except Exception:
            log.exception("scheduler error")
        _stop.wait(get_settings().scheduler_interval_s)


def _loop() -> None:
    maker = get_sessionmaker()
    poll = get_settings().worker_poll_s
    while not _stop.is_set():
        with maker() as db:
            try:
                busy = run_one(db)
            except Exception:
                log.exception("worker loop error")
                busy = False
        if not busy:
            _stop.wait(poll)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    n = get_settings().worker_threads
    signal.signal(signal.SIGTERM, lambda *_: _stop.set())
    signal.signal(signal.SIGINT, lambda *_: _stop.set())
    load_features()
    threads = [threading.Thread(target=_loop, name=f"worker-{i}", daemon=True) for i in range(n)]
    threads.append(threading.Thread(target=_scheduler_loop, name="scheduler", daemon=True))
    for t in threads:
        t.start()
    log.info("worker started threads=%d", n)
    while not _stop.is_set():
        time.sleep(0.5)
    for t in threads:
        t.join(timeout=30)


if __name__ == "__main__":
    main()
