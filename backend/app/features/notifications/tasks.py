import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.features.notifications import service
from app.registry import task


@task("send_notification")
def send_notification(db: Session, company_id: uuid.UUID, payload: dict[str, Any]) -> None:
    service.deliver(db, company_id, uuid.UUID(payload["id"]))
