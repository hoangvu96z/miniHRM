"""Registries filled by feature packages at import time."""

import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

TaskHandler = Callable[[Session, uuid.UUID, dict[str, Any]], None]
DailyJob = Callable[[Session, uuid.UUID], None]

TASKS: dict[str, TaskHandler] = {}
DAILY: dict[str, DailyJob] = {}


def task(type_: str) -> Callable[[TaskHandler], TaskHandler]:
    """Register a worker task handler(db, company_id, payload).

    Enqueue it with app.modules.tasks.enqueue.
    """

    def deco(fn: TaskHandler) -> TaskHandler:
        if type_ in TASKS:
            raise RuntimeError(f"task {type_} registered twice")
        TASKS[type_] = fn
        return fn

    return deco


def daily(name: str) -> Callable[[DailyJob], DailyJob]:
    """Register a job run once per company per day (Asia/Ho_Chi_Minh): job(db, company_id)."""

    def deco(fn: DailyJob) -> DailyJob:
        if name in DAILY:
            raise RuntimeError(f"daily job {name} registered twice")
        DAILY[name] = fn
        return fn

    return deco


def load_features() -> None:
    from app.features import import_feature_modules

    for sub in ("models", "tasks", "jobs"):
        list(import_feature_modules(sub))
