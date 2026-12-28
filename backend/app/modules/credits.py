"""M10: credit balance and append-only ledger."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Company, CreditLedger, CvFile


def grant(db: Session, company_id: uuid.UUID, amount: int, reason: str, note: str = "") -> None:
    db.execute(
        update(Company)
        .where(Company.id == company_id)
        .values(credit_balance=Company.credit_balance + amount)
    )
    db.add(CreditLedger(company_id=company_id, delta=amount, reason=reason, note=note))


def charge_cv(db: Session, company_id: uuid.UUID, cv_file_id: uuid.UUID) -> bool:
    """Charge 1 credit for a processed CV. Idempotent per CV file. Returns False if no credit left.

    Must run inside the same transaction that marks the CV done.
    """
    inserted = db.execute(
        insert(CreditLedger)
        .values(company_id=company_id, delta=-1, reason="cv_processed", ref_id=cv_file_id)
        .on_conflict_do_nothing(
            index_elements=["ref_id"], index_where=CreditLedger.reason == "cv_processed"
        )
        .returning(CreditLedger.id)
    ).scalar_one_or_none()
    if inserted is None:
        return True  # already charged on an earlier attempt
    updated = db.execute(
        update(Company)
        .where(Company.id == company_id, Company.credit_balance > 0)
        .values(credit_balance=Company.credit_balance - 1)
        .returning(Company.id)
    ).scalar_one_or_none()
    return updated is not None


def balance(db: Session, company_id: uuid.UUID) -> int:
    return int(db.scalar(select(Company.credit_balance).where(Company.id == company_id)) or 0)


def pending_cv_count(db: Session, company_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(CvFile)
            .where(CvFile.company_id == company_id, CvFile.status.in_(("queued", "processing")))
        )
        or 0
    )


def available_for_new(db: Session, company_id: uuid.UUID) -> int:
    """Credits not already reserved by CVs waiting in the queue."""
    return max(balance(db, company_id) - pending_cv_count(db, company_id), 0)


def history(db: Session, company_id: uuid.UUID, limit: int, offset: int) -> list[CreditLedger]:
    return list(
        db.scalars(
            select(CreditLedger)
            .where(CreditLedger.company_id == company_id)
            .order_by(CreditLedger.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
