"""Candidate list, detail and HR actions."""

import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from app.errors import NotFound
from app.models import Candidate, CvFile, Job, Score
from app.security import decrypt

SortKey = Literal["score", "years", "created"]


@dataclass
class CandidateRow:
    candidate: Candidate
    score: Score | None
    file: CvFile
    name: str | None
    email: str | None
    phone: str | None


def _latest_score_subq(company_id: uuid.UUID, job_id: uuid.UUID) -> Select[uuid.UUID, int]:
    return (
        select(Score.candidate_id, func.max(Score.criteria_version).label("v"))
        .where(Score.job_id == job_id, Score.company_id == company_id)
        .group_by(Score.candidate_id)
    )


def _rows(db: Session, stmt: Select) -> list[CandidateRow]:  # type: ignore[type-arg]
    out = []
    for cand, score, cv in db.execute(stmt).all():
        out.append(
            CandidateRow(
                cand,
                score,
                cv,
                decrypt(cand.name_enc),
                decrypt(cand.email_enc),
                decrypt(cand.phone_enc),
            )
        )
    return out


def list_for_job(
    db: Session,
    job: Job,
    *,
    status: str | None = None,
    min_score: float | None = None,
    passed_only: bool = False,
    hide_duplicates: bool = True,
    sort: SortKey = "score",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[CandidateRow], int]:
    latest = _latest_score_subq(job.company_id, job.id).subquery()
    s = aliased(Score)
    base = (
        select(Candidate, s, CvFile)
        .join(CvFile, CvFile.id == Candidate.cv_file_id)
        .outerjoin(latest, latest.c.candidate_id == Candidate.id)
        .outerjoin(s, (s.candidate_id == Candidate.id) & (s.criteria_version == latest.c.v))
        .where(Candidate.company_id == job.company_id, Candidate.job_id == job.id)
    )
    if status:
        base = base.where(Candidate.status == status)
    if min_score is not None:
        base = base.where(s.total >= min_score)
    if passed_only:
        base = base.where(s.passed_hard_filter.is_(True))
    if hide_duplicates:
        base = base.where(Candidate.duplicate_of_id.is_(None))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    years = Candidate.profile["total_years_experience"].as_float()
    order = {
        "score": [s.total.desc().nulls_last(), Candidate.created_at],
        "years": [years.desc().nulls_last(), s.total.desc().nulls_last()],
        "created": [Candidate.created_at.desc()],
    }[sort]
    return _rows(db, base.order_by(*order).limit(limit).offset(offset)), int(total)


def get_candidate(db: Session, company_id: uuid.UUID, candidate_id: uuid.UUID) -> CandidateRow:
    latest = (
        select(func.max(Score.criteria_version))
        .where(Score.candidate_id == candidate_id, Score.company_id == company_id)
        .scalar_subquery()
    )
    stmt = (
        select(Candidate, Score, CvFile)
        .join(CvFile, CvFile.id == Candidate.cv_file_id)
        .outerjoin(Score, (Score.candidate_id == Candidate.id) & (Score.criteria_version == latest))
        .where(Candidate.id == candidate_id, Candidate.company_id == company_id)
    )
    rows = _rows(db, stmt)
    if not rows:
        raise NotFound("Không tìm thấy ứng viên.")
    return rows[0]


def update_candidate(
    db: Session,
    company_id: uuid.UUID,
    candidate_id: uuid.UUID,
    status: str | None,
    note: str | None,
) -> CandidateRow:
    cand = db.scalar(
        select(Candidate).where(Candidate.id == candidate_id, Candidate.company_id == company_id)
    )
    if cand is None:
        raise NotFound("Không tìm thấy ứng viên.")
    if status is not None:
        cand.status = status
    if note is not None:
        cand.note = note
    db.commit()
    return get_candidate(db, company_id, candidate_id)


def bulk_status(
    db: Session, company_id: uuid.UUID, job_id: uuid.UUID, ids: list[uuid.UUID], status: str
) -> int:
    rows = list(
        db.scalars(
            select(Candidate).where(
                Candidate.company_id == company_id,
                Candidate.job_id == job_id,
                Candidate.id.in_(ids),
            )
        )
    )
    for c in rows:
        c.status = status
    db.commit()
    return len(rows)
