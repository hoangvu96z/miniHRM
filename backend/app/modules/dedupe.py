"""M5: mark a candidate as duplicate of an earlier one in the same job (same email or phone)."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Candidate


def find_duplicate(
    db: Session,
    company_id: uuid.UUID,
    job_id: uuid.UUID,
    email_hash: bytes | None,
    phone_hash: bytes | None,
    exclude_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    conds = []
    if email_hash:
        conds.append(Candidate.email_hash == email_hash)
    if phone_hash:
        conds.append(Candidate.phone_hash == phone_hash)
    if not conds:
        return None
    stmt = (
        select(Candidate.id)
        .where(Candidate.company_id == company_id, Candidate.job_id == job_id, or_(*conds))
        .where(Candidate.duplicate_of_id.is_(None))
        .order_by(Candidate.created_at)
        .limit(1)
    )
    if exclude_id:
        stmt = stmt.where(Candidate.id != exclude_id)
    return db.scalar(stmt)
