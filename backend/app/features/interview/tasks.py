import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.errors import DomainError, NotFound
from app.features.interview import service
from app.registry import task

log = logging.getLogger(__name__)


@task("interview_questions")
def generate_questions(db: Session, company_id: uuid.UUID, payload: dict[str, Any]) -> None:
    """Generate questions per candidate id; a bad candidate does not stop the rest."""
    for raw in payload.get("candidate_ids", []):
        try:
            service.generate_questions(db, company_id, uuid.UUID(raw))
            db.commit()
        except (DomainError, NotFound) as exc:
            db.rollback()
            log.warning("interview questions skipped candidate=%s err=%s", raw, exc.code)
