"""Runs registered daily jobs once per company per local day."""

import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Company, ScheduledRun
from app.registry import DAILY

log = logging.getLogger(__name__)
VN = ZoneInfo("Asia/Ho_Chi_Minh")


def today_vn() -> date:
    return datetime.now(VN).date()


def tick(db: Session) -> int:
    """Claim and run each (job, company) once per day. Returns number of runs executed."""
    day = today_vn()
    ran = 0
    company_ids = list(db.scalars(select(Company.id)))
    for name, job in DAILY.items():
        for cid in company_ids:
            claimed = db.execute(
                insert(ScheduledRun)
                .values(company_id=cid, job=name, run_date=day)
                .on_conflict_do_nothing(constraint="uq_scheduled_runs")
                .returning(ScheduledRun.id)
            ).scalar_one_or_none()
            db.commit()
            if claimed is None:
                continue
            try:
                job(db, cid)
                db.commit()
                ran += 1
            except Exception:
                db.rollback()
                log.exception("daily job failed job=%s company=%s", name, cid)
    return ran
