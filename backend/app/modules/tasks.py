"""Postgres-backed task queue (FOR UPDATE SKIP LOCKED)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Task


def enqueue(
    db: Session,
    company_id: uuid.UUID,
    type_: str,
    payload: dict[str, Any],
    run_after: datetime | None = None,
) -> Task:
    task = Task(company_id=company_id, type=type_, payload=payload)
    if run_after:
        task.run_after = run_after
    db.add(task)
    db.flush()
    return task


def claim(db: Session) -> Task | None:
    """Lock the next runnable task and mark it running. Commits."""
    now = datetime.now(UTC)
    stale = now - timedelta(seconds=get_settings().task_lock_timeout_s)
    stmt = (
        select(Task)
        .where(
            or_(
                (Task.status == "pending") & (Task.run_after <= now),
                (Task.status == "running") & (Task.locked_at < stale),
            )
        )
        .order_by(Task.run_after)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    task = db.scalar(stmt)
    if task is None:
        db.rollback()
        return None
    task.status = "running"
    task.locked_at = now
    task.attempts += 1
    db.commit()
    return task


def mark_done(db: Session, task_id: uuid.UUID) -> None:
    task = db.get(Task, task_id)
    if task:
        task.status = "done"
        task.last_error = None


def mark_retry_or_failed(db: Session, task_id: uuid.UUID, error: str) -> bool:
    """Schedule a retry with backoff. Returns True if the task is now permanently failed."""
    task = db.get(Task, task_id)
    if task is None:
        return True
    task.last_error = error[:500]
    if task.attempts >= get_settings().task_max_attempts:
        task.status = "failed"
        return True
    task.status = "pending"
    task.locked_at = None
    task.run_after = datetime.now(UTC) + timedelta(seconds=30 * 2 ** (task.attempts - 1))
    return False
