"""Jobs (vị trí tuyển dụng), criteria (M6) and upload handling."""

import uuid
from dataclasses import dataclass
from typing import IO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.client import CallContext, complete_json
from app.ai.schemas import CriteriaSuggestion, Criterion, HardFilters
from app.config import get_settings
from app.errors import Conflict, DomainError, InsufficientCredits, NotFound
from app.models import Candidate, CvFile, Job, Score, Task
from app.modules import credits, ingest, tasks


def get_job(db: Session, company_id: uuid.UUID, job_id: uuid.UUID) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.company_id == company_id))
    if job is None:
        raise NotFound("Không tìm thấy vị trí tuyển dụng.")
    return job


def create_job(db: Session, company_id: uuid.UUID, title: str, jd_text: str) -> Job:
    job = Job(company_id=company_id, title=title.strip(), jd_text=jd_text.strip())
    db.add(job)
    db.commit()
    return job


def update_job(
    db: Session, job: Job, title: str | None, jd_text: str | None, status: str | None
) -> Job:
    if title is not None:
        job.title = title.strip()
    if jd_text is not None:
        job.jd_text = jd_text.strip()
    if status is not None:
        job.status = status
    db.commit()
    return job


@dataclass
class JobStats:
    job: Job
    total: int
    done: int
    pending: int
    failed: int
    passed: int


def list_jobs(db: Session, company_id: uuid.UUID, limit: int, offset: int) -> list[JobStats]:
    file_stats = (
        select(
            CvFile.job_id,
            func.count().label("total"),
            func.count().filter(CvFile.status == "done").label("done"),
            func.count().filter(CvFile.status.in_(("queued", "processing"))).label("pending"),
            func.count().filter(CvFile.status.in_(("failed", "no_credit"))).label("failed"),
        )
        .where(CvFile.company_id == company_id)
        .group_by(CvFile.job_id)
        .subquery()
    )
    passed_stats = (
        select(Score.job_id, func.count(func.distinct(Score.candidate_id)).label("passed"))
        .join(Job, Job.id == Score.job_id)
        .where(
            Score.company_id == company_id,
            Score.passed_hard_filter.is_(True),
            Score.criteria_version == Job.criteria_version,
        )
        .group_by(Score.job_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Job,
            func.coalesce(file_stats.c.total, 0),
            func.coalesce(file_stats.c.done, 0),
            func.coalesce(file_stats.c.pending, 0),
            func.coalesce(file_stats.c.failed, 0),
            func.coalesce(passed_stats.c.passed, 0),
        )
        .outerjoin(file_stats, file_stats.c.job_id == Job.id)
        .outerjoin(passed_stats, passed_stats.c.job_id == Job.id)
        .where(Job.company_id == company_id)
        .order_by(Job.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [JobStats(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]


def request_criteria_suggestion(db: Session, job: Job) -> Job:
    if not job.jd_text.strip():
        raise DomainError("Vui lòng nhập mô tả công việc (JD) trước.", code="jd_empty")
    if job.criteria_status == "suggesting":
        return job
    job.criteria_status = "suggesting"
    tasks.enqueue(db, job.company_id, "suggest_criteria", {"job_id": str(job.id)})
    db.commit()
    return job


def run_criteria_suggestion(db: Session, company_id: uuid.UUID, job_id: uuid.UUID) -> None:
    """Worker side of M6. JD text is not candidate data, so it is sent as is."""
    job = get_job(db, company_id, job_id)
    if job.criteria_status != "suggesting":
        return
    ctx = CallContext(db=db, company_id=company_id, ref_id=job.id, purpose="criteria")
    try:
        out, _model = complete_json(
            ctx, prompts.load(prompts.CRITERIA_VERSION), job.jd_text, CriteriaSuggestion
        )
    except Exception:
        job.criteria_status = "failed"
        db.commit()
        raise
    _set_criteria(job, out.criteria, out.hard_filters)
    job.criteria_status = "idle"
    db.commit()


def _set_criteria(job: Job, criteria: list[Criterion], filters: HardFilters) -> None:
    ids = [c.id for c in criteria]
    if len(ids) != len(set(ids)):
        raise DomainError("Mã tiêu chí bị trùng.", code="duplicate_criterion_id")
    new_criteria = [c.model_dump() for c in criteria]
    new_filters = filters.model_dump()
    if new_criteria != job.criteria or new_filters != job.hard_filters:
        job.criteria = new_criteria
        job.hard_filters = new_filters
        job.criteria_version += 1


def save_criteria(db: Session, job: Job, criteria: list[Criterion], filters: HardFilters) -> Job:
    if job.criteria_status == "suggesting":
        raise Conflict("AI đang gợi ý tiêu chí, vui lòng đợi.", code="criteria_busy")
    _set_criteria(job, criteria, filters)
    db.commit()
    return job


# ---------------------------------------------------------------- uploads


@dataclass
class UploadItem:
    filename: str
    stream: IO[bytes]


@dataclass
class UploadResult:
    accepted: int
    duplicates: list[str]
    rejected: list[tuple[str, str]]  # (filename, reason code)
    zips: int


def upload_cvs(db: Session, job: Job, items: list[UploadItem]) -> UploadResult:
    s = get_settings()
    if not job.criteria:
        raise DomainError("Vui lòng lưu tiêu chí chấm điểm trước khi tải CV.", code="no_criteria")
    if len(items) > s.max_files_per_request:
        raise DomainError(
            f"Tối đa {s.max_files_per_request} file mỗi lần tải.", code="too_many_files"
        )

    stored: list[tuple[str, ingest.StoredFile]] = []
    rejected: list[tuple[str, str]] = []
    try:
        for item in items:
            name = (item.filename or "file")[:300]
            limit = s.max_zip_mb if name.lower().endswith(".zip") else s.max_file_mb
            try:
                sf = ingest.save_stream(item.stream, limit * 1024 * 1024)
            except Exception:
                rejected.append((name, "too_large"))
                continue
            if sf.mime == ingest.ZIP or sf.mime in ingest.CV_TYPES:
                stored.append((name, sf))
            else:
                sf.path.unlink(missing_ok=True)
                rejected.append((name, "unsupported_type"))

        cv_count = sum(1 for _, sf in stored if sf.mime != ingest.ZIP)
        available = credits.available_for_new(db, job.company_id)
        if cv_count > available:
            raise InsufficientCredits(
                f"Cần {cv_count} credit nhưng chỉ còn {available}. "
                "Vui lòng nạp thêm hoặc tải ít file hơn."
            )

        existing = set(
            db.scalars(
                select(CvFile.sha256).where(
                    CvFile.job_id == job.id, CvFile.company_id == job.company_id
                )
            )
        )
        duplicates: list[str] = []
        accepted = 0
        zips = 0
        for name, sf in stored:
            if sf.mime == ingest.ZIP:
                path = ingest.stash_zip(job.company_id, sf)
                tasks.enqueue(
                    db,
                    job.company_id,
                    "unzip",
                    {"job_id": str(job.id), "path": str(path), "name": name},
                )
                zips += 1
                continue
            if sf.sha256 in existing:
                sf.path.unlink(missing_ok=True)
                duplicates.append(name)
                continue
            existing.add(sf.sha256)
            _register_cv(db, job, name, sf)
            accepted += 1
        db.commit()
        return UploadResult(accepted=accepted, duplicates=duplicates, rejected=rejected, zips=zips)
    except BaseException:
        db.rollback()
        for _, sf in stored:
            sf.path.unlink(missing_ok=True)
        raise


def _register_cv(db: Session, job: Job, name: str, sf: ingest.StoredFile) -> CvFile:
    assert sf.mime is not None
    path = ingest.commit_to_storage(job.company_id, sf)
    cv = CvFile(
        company_id=job.company_id,
        job_id=job.id,
        original_name=name,
        storage_path=str(path),
        mime=sf.mime,
        size_bytes=sf.size,
        sha256=sf.sha256,
    )
    db.add(cv)
    db.flush()
    tasks.enqueue(db, job.company_id, "process_cv", {"cv_file_id": str(cv.id)})
    return cv


def run_unzip(db: Session, company_id: uuid.UUID, job_id: uuid.UUID, zip_path: str) -> None:
    job = get_job(db, company_id, job_id)
    path = get_settings().data_dir / "zips" / str(company_id) / zip_path.rsplit("/", 1)[-1]
    if not path.exists():
        return  # already processed
    entries, _skipped = ingest.unpack_zip(path)
    existing = set(
        db.scalars(
            select(CvFile.sha256).where(
                CvFile.job_id == job.id, CvFile.company_id == job.company_id
            )
        )
    )
    available = credits.available_for_new(db, company_id)
    for entry in entries:
        if entry.stored.sha256 in existing:
            entry.stored.path.unlink(missing_ok=True)
            continue
        existing.add(entry.stored.sha256)
        if available <= 0:
            target = ingest.commit_to_storage(company_id, entry.stored)
            db.add(
                CvFile(
                    company_id=company_id,
                    job_id=job.id,
                    original_name=entry.name,
                    storage_path=str(target),
                    mime=entry.stored.mime or "",
                    size_bytes=entry.stored.size,
                    sha256=entry.stored.sha256,
                    status="no_credit",
                    error_code="no_credit",
                )
            )
            continue
        _register_cv(db, job, entry.name, entry.stored)
        available -= 1
    db.commit()
    path.unlink(missing_ok=True)


@dataclass
class Progress:
    total: int
    queued: int
    processing: int
    done: int
    failed: int
    no_credit: int
    unzipping: int
    failures: list[tuple[uuid.UUID, str, str]]  # (cv_file_id, name, error code)


def progress(db: Session, job: Job) -> Progress:
    counts = dict(
        db.execute(
            select(CvFile.status, func.count())
            .where(CvFile.job_id == job.id)
            .group_by(CvFile.status)
        ).all()
    )
    unzipping = (
        db.scalar(
            select(func.count())
            .select_from(Task)
            .where(
                Task.company_id == job.company_id,
                Task.type == "unzip",
                Task.status.in_(("pending", "running")),
                Task.payload["job_id"].astext == str(job.id),
            )
        )
        or 0
    )
    failures = db.execute(
        select(CvFile.id, CvFile.original_name, func.coalesce(CvFile.error_code, "internal"))
        .where(
            CvFile.job_id == job.id,
            CvFile.company_id == job.company_id,
            CvFile.status.in_(("failed", "no_credit")),
        )
        .order_by(CvFile.created_at)
        .limit(200)
    ).all()
    return Progress(
        total=sum(counts.values()),
        queued=counts.get("queued", 0),
        processing=counts.get("processing", 0),
        done=counts.get("done", 0),
        failed=counts.get("failed", 0),
        no_credit=counts.get("no_credit", 0),
        unzipping=int(unzipping),
        failures=[(r[0], r[1], r[2]) for r in failures],
    )


def retry_failed(db: Session, job: Job) -> int:
    """Re-queue CVs that failed for our reasons or for lack of credit."""
    rows = list(
        db.scalars(
            select(CvFile).where(
                CvFile.job_id == job.id,
                CvFile.status.in_(("failed", "no_credit")),
                CvFile.error_code.in_(
                    (
                        "ocr_unavailable",
                        "llm_unavailable",
                        "llm_bad_output",
                        "internal",
                        "no_credit",
                    )
                ),
            )
        )
    )
    available = credits.available_for_new(db, job.company_id)
    count = 0
    for cv in rows[:available]:
        cv.status = "queued"
        cv.error_code = None
        tasks.enqueue(db, job.company_id, "process_cv", {"cv_file_id": str(cv.id)})
        count += 1
    db.commit()
    return count


def rescore_stale(db: Session, job: Job) -> int:
    """Re-queue processed CVs whose latest score uses older criteria. Not charged again."""
    latest = (
        select(Score.candidate_id, func.max(Score.criteria_version).label("v"))
        .where(Score.job_id == job.id, Score.company_id == job.company_id)
        .group_by(Score.candidate_id)
        .subquery()
    )
    rows = list(
        db.scalars(
            select(CvFile)
            .join(Candidate, Candidate.cv_file_id == CvFile.id)
            .join(latest, latest.c.candidate_id == Candidate.id)
            .where(
                CvFile.job_id == job.id, CvFile.status == "done", latest.c.v < job.criteria_version
            )
        )
    )
    for cv in rows:
        cv.status = "queued"
        tasks.enqueue(db, job.company_id, "process_cv", {"cv_file_id": str(cv.id)})
    db.commit()
    return len(rows)
