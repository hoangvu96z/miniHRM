import uuid

from sqlalchemy.orm import Session

from app.features.onboarding import service
from app.registry import daily


@daily("onboarding_reminders")
def onboarding_reminders(db: Session, company_id: uuid.UUID) -> None:
    service.send_daily(db, company_id)
