import uuid
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import update

from app.api.deps import DbDep, UserDep
from app.features.notifications import service
from app.models import Notification

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    subject: str
    body: str
    created_at: datetime
    read_at: datetime | None


@router.get("")
def my_inbox(db: DbDep, user: UserDep) -> list[NotificationOut]:
    if user.employee_id is None:
        return []
    return [
        NotificationOut(
            id=n.id, subject=n.subject, body=n.body, created_at=n.created_at, read_at=n.read_at
        )
        for n in service.inbox(db, user.company_id, user.employee_id)
    ]


@router.post("/read-all", status_code=204)
def read_all(db: DbDep, user: UserDep) -> None:
    if user.employee_id is None:
        return
    db.execute(
        update(Notification)
        .where(
            Notification.company_id == user.company_id,
            Notification.employee_id == user.employee_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
