import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.registry import task

from . import service


@task("policy_index")
def policy_index(db: Session, company_id: uuid.UUID, payload: dict[str, Any]) -> None:
    service.index_document(db, company_id, uuid.UUID(payload["document_id"]))
