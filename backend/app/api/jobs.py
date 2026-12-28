import uuid
from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.ai.schemas import Criterion, HardFilters
from app.api.deps import DbDep, LimitDep, OffsetDep, UserDep
from app.api.schemas import (
    CandidateList,
    CountOut,
    CriteriaIn,
    FailureOut,
    JobIn,
    JobListItem,
    JobOut,
    JobPatch,
    ProgressOut,
    UploadOut,
)
from app.api.views import candidate_item
from app.errors import PIPELINE_ERROR_MESSAGES
from app.models import Job
from app.modules import candidates, export, jobs

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        title=job.title,
        jd_text=job.jd_text,
        criteria=[Criterion.model_validate(c) for c in job.criteria],
        hard_filters=HardFilters.model_validate(job.hard_filters),
        criteria_version=job.criteria_version,
        criteria_status=job.criteria_status,
        status=job.status,
        created_at=job.created_at,
    )


@router.get("")
def list_jobs(
    db: DbDep, user: UserDep, limit: LimitDep = 50, offset: OffsetDep = 0
) -> list[JobListItem]:
    return [
        JobListItem(
            id=s.job.id,
            title=s.job.title,
            status=s.job.status,
            created_at=s.job.created_at,
            cv_total=s.total,
            cv_done=s.done,
            cv_pending=s.pending,
            cv_failed=s.failed,
            passed=s.passed,
        )
        for s in jobs.list_jobs(db, user.company_id, limit, offset)
    ]


@router.post("", status_code=201)
def create_job(body: JobIn, db: DbDep, user: UserDep) -> JobOut:
    return _out(jobs.create_job(db, user.company_id, body.title, body.jd_text))


@router.get("/{job_id}")
def get_job(job_id: uuid.UUID, db: DbDep, user: UserDep) -> JobOut:
    return _out(jobs.get_job(db, user.company_id, job_id))


@router.patch("/{job_id}")
def patch_job(job_id: uuid.UUID, body: JobPatch, db: DbDep, user: UserDep) -> JobOut:
    job = jobs.get_job(db, user.company_id, job_id)
    return _out(jobs.update_job(db, job, body.title, body.jd_text, body.status))


@router.post("/{job_id}/criteria/suggest", status_code=202)
def suggest_criteria(job_id: uuid.UUID, db: DbDep, user: UserDep) -> JobOut:
    job = jobs.get_job(db, user.company_id, job_id)
    return _out(jobs.request_criteria_suggestion(db, job))


@router.put("/{job_id}/criteria")
def put_criteria(job_id: uuid.UUID, body: CriteriaIn, db: DbDep, user: UserDep) -> JobOut:
    job = jobs.get_job(db, user.company_id, job_id)
    return _out(jobs.save_criteria(db, job, body.criteria, body.hard_filters))


# Body limit is enforced per file while streaming; this caps the whole request.
@router.post("/{job_id}/cvs", status_code=202, max_body_size=1024 * 1024 * 1024)
def upload_cvs(
    job_id: uuid.UUID, db: DbDep, user: UserDep, files: Annotated[list[UploadFile], File()]
) -> UploadOut:
    job = jobs.get_job(db, user.company_id, job_id)
    items = [jobs.UploadItem(filename=f.filename or "file", stream=f.file) for f in files]
    r = jobs.upload_cvs(db, job, items)
    return UploadOut(
        accepted=r.accepted,
        zips=r.zips,
        duplicates=r.duplicates,
        rejected=[{"name": n, "code": c} for n, c in r.rejected],
    )


@router.get("/{job_id}/progress")
def progress(job_id: uuid.UUID, db: DbDep, user: UserDep) -> ProgressOut:
    job = jobs.get_job(db, user.company_id, job_id)
    p = jobs.progress(db, job)
    return ProgressOut(
        total=p.total,
        queued=p.queued,
        processing=p.processing,
        done=p.done,
        failed=p.failed,
        no_credit=p.no_credit,
        unzipping=p.unzipping,
        failures=[
            FailureOut(
                cv_file_id=i,
                name=n,
                code=c,
                message=PIPELINE_ERROR_MESSAGES.get(c, PIPELINE_ERROR_MESSAGES["internal"]),
            )
            for i, n, c in p.failures
        ],
    )


@router.post("/{job_id}/retry-failed")
def retry_failed(job_id: uuid.UUID, db: DbDep, user: UserDep) -> CountOut:
    job = jobs.get_job(db, user.company_id, job_id)
    return CountOut(count=jobs.retry_failed(db, job))


@router.post("/{job_id}/rescore")
def rescore(job_id: uuid.UUID, db: DbDep, user: UserDep) -> CountOut:
    job = jobs.get_job(db, user.company_id, job_id)
    return CountOut(count=jobs.rescore_stale(db, job))


@router.get("/{job_id}/candidates")
def list_candidates(
    job_id: uuid.UUID,
    db: DbDep,
    user: UserDep,
    status: Annotated[str | None, Query(pattern="^(new|shortlisted|rejected)$")] = None,
    min_score: Annotated[float | None, Query(ge=0, le=100)] = None,
    passed_only: bool = False,
    hide_duplicates: bool = True,
    sort: candidates.SortKey = "score",
    limit: LimitDep = 50,
    offset: OffsetDep = 0,
) -> CandidateList:
    job = jobs.get_job(db, user.company_id, job_id)
    rows, total = candidates.list_for_job(
        db,
        job,
        status=status,
        min_score=min_score,
        passed_only=passed_only,
        hide_duplicates=hide_duplicates,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return CandidateList(items=[candidate_item(r, job.criteria_version) for r in rows], total=total)


@router.get("/{job_id}/export.xlsx")
def export_xlsx(job_id: uuid.UUID, db: DbDep, user: UserDep) -> Response:
    job = jobs.get_job(db, user.company_id, job_id)
    data = export.export_job(db, job)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="ung-vien-{job.id}.xlsx"'},
    )
