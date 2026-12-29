import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.registry import task

from . import service


@task("idcard_scan")
def idcard_scan(db: Session, company_id: uuid.UUID, payload: dict[str, Any]) -> None:
    service.process_scan(db, company_id, uuid.UUID(payload["record_id"]))
