import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DbDep, HrDep
from app.errors import DomainError
from app.features.interview import service
from app.features.interview.models import InterviewOffer, InterviewQuestionSet, InterviewSchedule
from app.models import Candidate
from app.modules import tasks

router = APIRouter(prefix="/api/interview", tags=["interview"])


# ---------- top candidates + questions ----------


class TopCandidate(BaseModel):
    candidate_id: uuid.UUID
    name: str
    total: float
    headline: str
    gaps: list[str]
    has_questions: bool


@router.get("/jobs/{job_id}/top-candidates")
def top_candidates(
    job_id: uuid.UUID,
    db: DbDep,
    user: HrDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[TopCandidate]:
    rows = service.top_candidates(db, user.company_id, job_id, limit)
    have = set(
        db.scalars(
            select(InterviewQuestionSet.candidate_id).where(
                InterviewQuestionSet.company_id == user.company_id,
                InterviewQuestionSet.job_id == job_id,
            )
        )
    )
    return [
        TopCandidate(
            candidate_id=c.id,
            name=service.candidate_name(c),
            total=s.total,
            headline=str(c.profile.get("headline") or ""),
            gaps=[str(g.get("name")) for g in service.gaps_of(s.breakdown)[:3]],
            has_questions=c.id in have,
        )
        for c, s in rows
    ]


class QuestionsRequest(BaseModel):
    candidate_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


class Queued(BaseModel):
    queued: int


@router.post("/jobs/{job_id}/questions", status_code=202)
def request_questions(job_id: uuid.UUID, body: QuestionsRequest, db: DbDep, user: HrDep) -> Queued:
    service.get_job(db, user.company_id, job_id)
    ids = set(
        db.scalars(
            select(Candidate.id).where(
                Candidate.company_id == user.company_id,
                Candidate.job_id == job_id,
                Candidate.id.in_(body.candidate_ids),
            )
        )
    )
    if len(ids) != len(set(body.candidate_ids)):
        raise DomainError("Có ứng viên không thuộc vị trí này.", code="bad_candidates")
    tasks.enqueue(
        db, user.company_id, "interview_questions", {"candidate_ids": [str(i) for i in ids]}
    )
    db.commit()
    return Queued(queued=len(ids))


class QuestionOut(BaseModel):
    criterion_id: str
    criterion: str
    question: str
    purpose: str


class QuestionSetOut(BaseModel):
    candidate_id: uuid.UUID
    questions: list[QuestionOut]
    created_at: datetime


def _qs_out(q: InterviewQuestionSet) -> QuestionSetOut:
    return QuestionSetOut(
        candidate_id=q.candidate_id,
        questions=[QuestionOut(**x) for x in q.questions],
        created_at=q.created_at,
    )


@router.get("/candidates/{candidate_id}/questions")
def get_questions(candidate_id: uuid.UUID, db: DbDep, user: HrDep) -> QuestionSetOut | None:
    service.get_candidate(db, user.company_id, candidate_id)
    q = service.get_questions(db, user.company_id, candidate_id)
    return _qs_out(q) if q else None


# ---------- schedules ----------


class ScheduleIn(BaseModel):
    candidate_id: uuid.UUID
    scheduled_at: datetime
    location: str = Field(default="", max_length=500)
    interviewer_id: uuid.UUID | None = None


class SchedulePatch(BaseModel):
    scheduled_at: datetime | None = None
    location: str | None = Field(default=None, max_length=500)
    interviewer_id: uuid.UUID | None = None
    status: Literal["scheduled", "done", "cancelled"] | None = None


class ScheduleOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: str
    scheduled_at: datetime
    location: str
    interviewer_id: uuid.UUID | None
    interviewer_name: str | None
    status: str
    invite_sent_at: datetime | None


def _sched_out(db: DbDep, company_id: uuid.UUID, s: InterviewSchedule) -> ScheduleOut:
    cand = service.get_candidate(db, company_id, s.candidate_id)
    return ScheduleOut(
        id=s.id,
        job_id=s.job_id,
        candidate_id=s.candidate_id,
        candidate_name=service.candidate_name(cand),
        scheduled_at=s.scheduled_at,
        location=s.location,
        interviewer_id=s.interviewer_id,
        interviewer_name=service.interviewer_name(db, company_id, s.interviewer_id),
        status=s.status,
        invite_sent_at=s.invite_sent_at,
    )


@router.post("/schedules", status_code=201)
def create_schedule(body: ScheduleIn, db: DbDep, user: HrDep) -> ScheduleOut:
    s = service.create_schedule(db, user.company_id, **body.model_dump())
    db.commit()
    return _sched_out(db, user.company_id, s)


@router.get("/schedules")
def list_schedules(db: DbDep, user: HrDep, job_id: uuid.UUID | None = None) -> list[ScheduleOut]:
    return [
        _sched_out(db, user.company_id, s)
        for s in service.list_schedules(db, user.company_id, job_id)
    ]


@router.patch("/schedules/{schedule_id}")
def patch_schedule(
    schedule_id: uuid.UUID, body: SchedulePatch, db: DbDep, user: HrDep
) -> ScheduleOut:
    s = service.get_schedule(db, user.company_id, schedule_id)
    data = body.model_dump(exclude_unset=True)
    if "interviewer_id" in data and data["interviewer_id"]:
        from app.features.employees.service import get_employee

        get_employee(db, user.company_id, data["interviewer_id"])
    for k, v in data.items():
        if v is None and k in ("scheduled_at", "location", "status"):
            continue
        setattr(s, k, v)
    db.commit()
    return _sched_out(db, user.company_id, s)


class InviteIn(BaseModel):
    channels: list[Literal["email", "zalo"]] = Field(min_length=1, max_length=2)


class InviteOut(BaseModel):
    queued: list[str]


@router.post("/schedules/{schedule_id}/send-invite")
def send_invite(schedule_id: uuid.UUID, body: InviteIn, db: DbDep, user: HrDep) -> InviteOut:
    s = service.get_schedule(db, user.company_id, schedule_id)
    queued = service.send_invite(db, user.company_id, s, list(dict.fromkeys(body.channels)))
    db.commit()
    return InviteOut(queued=queued)


# ---------- templates ----------


class TemplateIO(BaseModel):
    kind: str
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=5000)


PLACEHOLDERS = ["{ten_ung_vien}", "{vi_tri}", "{thoi_gian}", "{dia_diem}", "{cong_ty}"]


class TemplatesOut(BaseModel):
    placeholders: list[str]
    items: list[TemplateIO]


@router.get("/templates")
def templates(db: DbDep, user: HrDep) -> TemplatesOut:
    items = []
    for kind in service.KINDS:
        subject, body = service.get_template(db, user.company_id, kind)
        items.append(TemplateIO(kind=kind, subject=subject, body=body))
    return TemplatesOut(
        placeholders=PLACEHOLDERS + ["{muc_luong} (chỉ thư mời nhận việc)"], items=items
    )


@router.put("/templates")
def put_template(body: TemplateIO, db: DbDep, user: HrDep) -> TemplateIO:
    service.save_template(db, user.company_id, body.kind, body.subject, body.body)
    db.commit()
    return body


# ---------- offers ----------


class OfferIn(BaseModel):
    candidate_id: uuid.UUID
    position: str | None = Field(default=None, max_length=300)
    salary: str = Field(default="", max_length=200)
    start_date: date | None = None
    location: str = Field(default="", max_length=500)


class OfferOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    position: str
    salary: str
    start_date: date | None
    location: str
    sent_at: datetime | None
    subject: str
    body: str


def _offer_out(db: DbDep, company_id: uuid.UUID, o: InterviewOffer) -> OfferOut:
    subject, body = service.render_offer(db, company_id, o)
    return OfferOut(
        id=o.id,
        job_id=o.job_id,
        candidate_id=o.candidate_id,
        position=o.position,
        salary=o.salary,
        start_date=o.start_date,
        location=o.location,
        sent_at=o.sent_at,
        subject=subject,
        body=body,
    )


@router.post("/offers", status_code=201)
def create_offer(body: OfferIn, db: DbDep, user: HrDep) -> OfferOut:
    o = service.create_offer(db, user.company_id, **body.model_dump())
    db.commit()
    return _offer_out(db, user.company_id, o)


@router.get("/offers")
def list_offers(db: DbDep, user: HrDep, job_id: uuid.UUID | None = None) -> list[OfferOut]:
    return [
        _offer_out(db, user.company_id, o) for o in service.list_offers(db, user.company_id, job_id)
    ]


@router.get("/offers/{offer_id}/docx")
def offer_docx(offer_id: uuid.UUID, db: DbDep, user: HrDep) -> Response:
    o = service.get_offer(db, user.company_id, offer_id)
    data: Any = service.offer_docx(db, user.company_id, o)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="offer-{o.id}.docx"'},
    )


@router.post("/offers/{offer_id}/send")
def send_offer(offer_id: uuid.UUID, db: DbDep, user: HrDep) -> OfferOut:
    o = service.get_offer(db, user.company_id, offer_id)
    service.send_offer(db, user.company_id, o)
    db.commit()
    return _offer_out(db, user.company_id, o)
