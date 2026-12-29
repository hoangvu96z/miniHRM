import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.features.training import service
from app.registry import task


@task("training_generate")
def training_generate(db: Session, company_id: uuid.UUID, payload: dict[str, Any]) -> None:
    service.generate_questions(db, company_id, uuid.UUID(payload["course_id"]))
