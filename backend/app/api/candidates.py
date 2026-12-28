import uuid
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.api.deps import DbDep, UserDep
from app.api.schemas import BulkStatusIn, CandidateDetail, CandidatePatch, CountOut
from app.api.views import candidate_detail
from app.config import get_settings
from app.errors import NotFound
from app.modules import candidates, jobs

router = APIRouter(prefix="/api", tags=["candidates"])


@router.get("/candidates/{candidate_id}")
def get_candidate(candidate_id: uuid.UUID, db: DbDep, user: UserDep) -> CandidateDetail:
    r = candidates.get_candidate(db, user.company_id, candidate_id)
    job = jobs.get_job(db, user.company_id, r.candidate.job_id)
    return candidate_detail(r, job.criteria_version)


@router.patch("/candidates/{candidate_id}")
def patch_candidate(
    candidate_id: uuid.UUID, body: CandidatePatch, db: DbDep, user: UserDep
) -> CandidateDetail:
    r = candidates.update_candidate(db, user.company_id, candidate_id, body.status, body.note)
    job = jobs.get_job(db, user.company_id, r.candidate.job_id)
    return candidate_detail(r, job.criteria_version)


@router.post("/jobs/{job_id}/candidates/bulk-status")
def bulk_status(job_id: uuid.UUID, body: BulkStatusIn, db: DbDep, user: UserDep) -> CountOut:
    jobs.get_job(db, user.company_id, job_id)
    return CountOut(
        count=candidates.bulk_status(db, user.company_id, job_id, body.ids, body.status)
    )


@router.get("/candidates/{candidate_id}/file")
def candidate_file(candidate_id: uuid.UUID, db: DbDep, user: UserDep) -> FileResponse:
    r = candidates.get_candidate(db, user.company_id, candidate_id)
    path = Path(r.file.storage_path).resolve()
    root = (get_settings().data_dir / "cv" / str(user.company_id)).resolve()
    if root not in path.parents or not path.exists():
        raise NotFound("Không tìm thấy file CV.")
    return FileResponse(
        path,
        media_type=r.file.mime,
        filename=r.file.original_name,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
