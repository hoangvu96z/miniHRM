"""Map module rows to API models."""

from app.api.schemas import CandidateDetail, CandidateListItem
from app.modules.candidates import CandidateRow


def candidate_item(r: CandidateRow, current_version: int | None) -> CandidateListItem:
    p = r.candidate.profile or {}
    return CandidateListItem(
        id=r.candidate.id,
        name=r.name,
        total=r.score.total if r.score else None,
        passed_hard_filter=r.score.passed_hard_filter if r.score else None,
        hard_filter_reasons=r.score.hard_filter_reasons if r.score else [],
        years_experience=p.get("total_years_experience"),
        location=p.get("location", "") or "",
        headline=p.get("headline", "") or "",
        top_skills=list(p.get("skills", []))[:8],
        cv_language=r.candidate.cv_language,
        status=r.candidate.status,
        is_duplicate=r.candidate.duplicate_of_id is not None,
        stale_score=bool(
            r.score and current_version and r.score.criteria_version < current_version
        ),
        file_name=r.file.original_name,
    )


def candidate_detail(r: CandidateRow, current_version: int | None) -> CandidateDetail:
    base = candidate_item(r, current_version)
    return CandidateDetail(
        **base.model_dump(),
        job_id=r.candidate.job_id,
        email=r.email,
        phone=r.phone,
        profile=r.candidate.profile or {},
        breakdown=r.score.breakdown if r.score else [],
        summary=r.score.summary if r.score else "",
        note=r.candidate.note,
        file_mime=r.file.mime,
        extract_method=r.file.extract_method,
        duplicate_of_id=r.candidate.duplicate_of_id,
        model=r.score.model if r.score else None,
    )
