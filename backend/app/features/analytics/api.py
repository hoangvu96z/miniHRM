import uuid
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DbDep, HrDep, UserDep
from app.features.analytics import service
from app.features.analytics.models import PulseParticipation, PulseSurvey

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


# ------------------------------------------------------------------ dashboard + risks
class DeptCount(BaseModel):
    department: str
    count: int


class JoinLeave(BaseModel):
    month: str
    joins: int
    leaves: int


class LatePoint(BaseModel):
    month: str
    late_count: int
    late_employees: int


class LeavePoint(BaseModel):
    month: str
    days: float
    requests: int


class Available(BaseModel):
    attendance: bool
    leave: bool


class DashboardOut(BaseModel):
    headcount: int
    by_status: dict[str, int]
    by_department: list[DeptCount]
    joins_leaves: list[JoinLeave]
    late_trend: list[LatePoint] | None
    leave_usage: list[LeavePoint] | None
    available: Available


@router.get("/dashboard")
def dashboard(db: DbDep, user: HrDep) -> DashboardOut:
    return DashboardOut.model_validate(service.dashboard(db, user.company_id))


class RiskOut(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    department: str
    level: Literal["low", "medium", "high"]
    reasons: list[str]


@router.get("/risks")
def risks(db: DbDep, user: HrDep) -> list[RiskOut]:
    return [RiskOut.model_validate(r) for r in service.turnover_risks(db, user.company_id)]


# ------------------------------------------------------------------ pulse surveys
class QuestionIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    kind: Literal["scale", "text"] = "scale"


class SurveyIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    questions: list[QuestionIn] = Field(min_length=1, max_length=service.MAX_QUESTIONS)


class SurveyQuestion(BaseModel):
    id: str
    text: str
    kind: str


class SurveyOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    questions: list[SurveyQuestion]
    response_count: int | None = None
    answered: bool | None = None
    created_on: date


def survey_out(s: PulseSurvey, **extra: Any) -> SurveyOut:
    return SurveyOut(
        id=s.id,
        title=s.title,
        status=s.status,
        questions=[SurveyQuestion(**q) for q in s.questions],
        created_on=s.created_at.date(),
        **extra,
    )


@router.post("/surveys", status_code=201)
def create_survey(body: SurveyIn, db: DbDep, user: HrDep) -> SurveyOut:
    s = service.create_survey(
        db, user.company_id, body.title, [(q.text, q.kind) for q in body.questions]
    )
    db.commit()
    return survey_out(s, response_count=0)


@router.get("/surveys")
def list_surveys(db: DbDep, user: HrDep) -> list[SurveyOut]:
    rows = db.scalars(
        select(PulseSurvey)
        .where(PulseSurvey.company_id == user.company_id)
        .order_by(PulseSurvey.created_at.desc())
        .limit(200)
    )
    return [survey_out(s, response_count=service.response_count(db, s)) for s in rows]


@router.get("/my-surveys")
def my_surveys(db: DbDep, user: UserDep) -> list[SurveyOut]:
    if user.employee_id is None:
        return []
    done = set(
        db.scalars(
            select(PulseParticipation.survey_id).where(
                PulseParticipation.employee_id == user.employee_id,
                PulseParticipation.company_id == user.company_id,
            )
        )
    )
    rows = db.scalars(
        select(PulseSurvey)
        .where(PulseSurvey.company_id == user.company_id, PulseSurvey.status == "open")
        .order_by(PulseSurvey.created_at.desc())
        .limit(50)
    )
    return [survey_out(s, answered=s.id in done) for s in rows]


class AnswerIn(BaseModel):
    question_id: str = Field(max_length=20)
    value: int | None = Field(default=None, ge=1, le=5)
    text: str = Field(default="", max_length=2000)


class RespondIn(BaseModel):
    answers: list[AnswerIn] = Field(max_length=service.MAX_QUESTIONS)


@router.post("/surveys/{survey_id}/respond", status_code=201)
def respond(survey_id: uuid.UUID, body: RespondIn, db: DbDep, user: UserDep) -> dict[str, bool]:
    s = service.get_survey(db, user.company_id, survey_id)
    service.respond(db, user, s, [a.model_dump() for a in body.answers])
    db.commit()
    return {"ok": True}


@router.post("/surveys/{survey_id}/close")
def close_survey(survey_id: uuid.UUID, db: DbDep, user: HrDep) -> SurveyOut:
    s = service.get_survey(db, user.company_id, survey_id)
    s.status = "closed"
    db.commit()
    return survey_out(s, response_count=service.response_count(db, s))


class ScaleResult(BaseModel):
    question_id: str
    text: str
    average: float | None
    distribution: dict[str, int]


class Theme(BaseModel):
    theme: str
    count: int
    percent: int


class Summary(BaseModel):
    themes: list[Theme]
    text_answers: int


class ResultsOut(BaseModel):
    response_count: int
    min_responses: int
    hidden: bool
    scales: list[ScaleResult]
    text_answers: int
    summary: Summary | None


@router.get("/surveys/{survey_id}/results")
def survey_results(survey_id: uuid.UUID, db: DbDep, user: HrDep) -> ResultsOut:
    s = service.get_survey(db, user.company_id, survey_id)
    return ResultsOut.model_validate(service.results(db, s))


@router.post("/surveys/{survey_id}/summarize")
def summarize_survey(survey_id: uuid.UUID, db: DbDep, user: HrDep) -> Summary:
    s = service.get_survey(db, user.company_id, survey_id)
    out = service.summarize(db, s)
    db.commit()
    return Summary.model_validate(out)
