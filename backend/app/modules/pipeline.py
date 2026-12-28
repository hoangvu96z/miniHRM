"""Per-CV pipeline run by the worker.

extract -> redact -> parse_score -> hard filters -> dedupe -> save + charge.
"""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.client import CallContext
from app.ai.schemas import Criterion, HardFilters
from app.errors import PipelineError
from app.models import Candidate, CvFile, Job, Score
from app.modules import credits, dedupe, extract, hard_filter, parse_score, redact
from app.security import email_hash, encrypt, phone_hash

log = logging.getLogger(__name__)


def _fail(db: Session, cv: CvFile, code: str, *, charge: bool) -> None:
    """Mark a CV failed. Failures caused by the file itself are charged (see steering)."""
    cv.status = "failed"
    cv.error_code = code
    cv.processed_at = datetime.now(UTC)
    if charge:
        credits.charge_cv(db, cv.company_id, cv.id)
    db.commit()


def process_cv(
    db: Session, company_id: uuid.UUID, cv_file_id: uuid.UUID, *, final_attempt: bool
) -> None:
    """Idempotent. Raises PipelineError(retryable=True) to ask the worker for a retry."""
    cv = db.scalar(
        select(CvFile)
        .where(CvFile.id == cv_file_id, CvFile.company_id == company_id)
        .execution_options(populate_existing=True)
    )
    if cv is None or cv.status in ("done", "failed", "no_credit"):
        return
    job = db.scalar(select(Job).where(Job.id == cv.job_id, Job.company_id == company_id))
    if job is None:
        return
    criteria = [Criterion.model_validate(c) for c in job.criteria]
    filters = HardFilters.model_validate(job.hard_filters)
    criteria_version = job.criteria_version
    cv.status = "processing"
    db.commit()

    ctx = CallContext(db=db, company_id=company_id, ref_id=cv.id, purpose="parse_score")
    try:
        ctx.purpose = "ocr"
        extracted = extract.extract(ctx, Path(cv.storage_path), cv.original_name, cv.mime)
        db.commit()  # persist ai_calls for OCR even if later steps fail
        red = redact.redact(extracted.text)
        ctx.purpose = "parse_score"
        scored = parse_score.parse_and_score(ctx, criteria, red.text)
        db.commit()
    except PipelineError as exc:
        db.commit()  # keep ai_calls rows
        if exc.file_fault:
            _fail(db, cv, exc.code, charge=True)
            return
        if exc.retryable and not final_attempt:
            cv.status = "queued"
            db.commit()
            raise
        _fail(db, cv, exc.code, charge=False)
        return

    passed, reasons = hard_filter.evaluate(filters, scored.profile)
    e_hash, p_hash = email_hash(red.email), phone_hash(red.phone)

    cand = db.scalar(
        select(Candidate).where(Candidate.cv_file_id == cv.id, Candidate.company_id == company_id)
    )
    if cand is None:
        cand = Candidate(company_id=company_id, job_id=cv.job_id, cv_file_id=cv.id)
        db.add(cand)
    cand.name_enc = encrypt(red.name)
    cand.email_enc = encrypt(red.email)
    cand.phone_enc = encrypt(red.phone)
    cand.email_hash = e_hash
    cand.phone_hash = p_hash
    cand.cv_language = scored.profile.cv_language[:10]
    cand.profile = scored.profile.model_dump()
    db.flush()
    if cand.duplicate_of_id is None:
        cand.duplicate_of_id = dedupe.find_duplicate(
            db, company_id, cv.job_id, e_hash, p_hash, exclude_id=cand.id
        )
    db.execute(
        insert(Score)
        .values(
            company_id=company_id,
            candidate_id=cand.id,
            job_id=cv.job_id,
            total=scored.total,
            passed_hard_filter=passed,
            hard_filter_reasons=reasons,
            breakdown=scored.breakdown,
            summary=scored.summary,
            model=scored.model,
            criteria_version=criteria_version,
        )
        .on_conflict_do_nothing(constraint="uq_scores_candidate_version")
    )
    cv.page_count = extracted.pages
    cv.extract_method = extracted.method
    cv.status = "done"
    cv.error_code = None
    cv.processed_at = datetime.now(UTC)
    if not credits.charge_cv(db, company_id, cv.id):
        db.rollback()
        cv = db.scalar(
            select(CvFile).where(CvFile.id == cv_file_id, CvFile.company_id == company_id)
        )
        assert cv is not None
        cv.status = "no_credit"
        cv.error_code = "no_credit"
        db.commit()
        return
    db.commit()
    log.info("cv processed id=%s method=%s total=%.1f", cv.id, extracted.method, scored.total)
