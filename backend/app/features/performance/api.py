import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import DbDep, HrDep, ManagerDep, UserDep
from app.errors import Forbidden, NotFound
from app.features.performance import service
from app.features.performance.models import (
    PerformanceCycle,
    PerformanceReview,
    PerformanceTemplate,
)
from app.features.performance.service import Kpi
from app.models import Employee

router = APIRouter(prefix="/api/performance", tags=["performance"])


# ------------------------------------------------------------------ templates
class SuggestIn(BaseModel):
    industry: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=200)


class KpiOut(BaseModel):
    name: str
    weight: int
    measure: str
    target: str


class SuggestOut(BaseModel):
    kpis: list[KpiOut]


@router.post("/kpi-suggest")
def kpi_suggest(body: SuggestIn, db: DbDep, user: HrDep) -> SuggestOut:
    kpis = service.suggest_kpis(db, user.company_id, body.industry, body.job_title)
    db.commit()  # keeps the ai_calls row
    return SuggestOut(kpis=[KpiOut(**k) for k in kpis])


class TemplateIn(BaseModel):
    industry: str = Field(default="", max_length=200)
    job_title: str = Field(min_length=1, max_length=200)
    kpis: list[Kpi] = Field(min_length=1, max_length=15)


class TemplateOut(BaseModel):
    id: uuid.UUID
    industry: str
    job_title: str
    kpis: list[KpiOut]


def template_out(t: PerformanceTemplate) -> TemplateOut:
    return TemplateOut(
        id=t.id, industry=t.industry, job_title=t.job_title, kpis=[KpiOut(**k) for k in t.kpis]
    )


@router.get("/templates")
def list_templates(db: DbDep, user: HrDep) -> list[TemplateOut]:
    rows = db.scalars(
        select(PerformanceTemplate)
        .where(PerformanceTemplate.company_id == user.company_id)
        .order_by(PerformanceTemplate.created_at.desc())
        .limit(200)
    )
    return [template_out(t) for t in rows]


@router.post("/templates", status_code=201)
def create_template(body: TemplateIn, db: DbDep, user: HrDep) -> TemplateOut:
    t = PerformanceTemplate(
        company_id=user.company_id,
        industry=body.industry,
        job_title=body.job_title,
        kpis=service.normalize_weights(body.kpis),
    )
    db.add(t)
    db.commit()
    return template_out(t)


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(template_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    db.delete(service.get_template(db, user.company_id, template_id))
    db.commit()


# ------------------------------------------------------------------ cycles
class CycleIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    period_type: Literal["monthly", "quarterly"]
    start_date: date
    end_date: date


class CycleOut(BaseModel):
    id: uuid.UUID
    name: str
    period_type: str
    start_date: date
    end_date: date
    status: str


def cycle_out(c: PerformanceCycle) -> CycleOut:
    return CycleOut(
        id=c.id,
        name=c.name,
        period_type=c.period_type,
        start_date=c.start_date,
        end_date=c.end_date,
        status=c.status,
    )


@router.get("/cycles")
def list_cycles(db: DbDep, user: ManagerDep) -> list[CycleOut]:
    rows = db.scalars(
        select(PerformanceCycle)
        .where(PerformanceCycle.company_id == user.company_id)
        .order_by(PerformanceCycle.start_date.desc())
        .limit(200)
    )
    return [cycle_out(c) for c in rows]


@router.post("/cycles", status_code=201)
def create_cycle(body: CycleIn, db: DbDep, user: HrDep) -> CycleOut:
    service.validate_period(body.start_date, body.end_date)
    c = PerformanceCycle(company_id=user.company_id, **body.model_dump())
    db.add(c)
    db.commit()
    return cycle_out(c)


@router.post("/cycles/{cycle_id}/close")
def close_cycle(cycle_id: uuid.UUID, db: DbDep, user: HrDep) -> CycleOut:
    c = service.get_cycle(db, user.company_id, cycle_id)
    c.status = "closed"
    db.commit()
    return cycle_out(c)


class AssignIn(BaseModel):
    employee_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    template_id: uuid.UUID | None = None
    kpis: list[Kpi] | None = Field(default=None, max_length=15)


class AssignOut(BaseModel):
    assigned: int


@router.post("/cycles/{cycle_id}/assign", status_code=201)
def assign(cycle_id: uuid.UUID, body: AssignIn, db: DbDep, user: HrDep) -> AssignOut:
    cycle = service.get_cycle(db, user.company_id, cycle_id)
    if body.template_id is not None:
        kpis = service.get_template(db, user.company_id, body.template_id).kpis
    elif body.kpis:
        kpis = service.normalize_weights(body.kpis)
    else:
        raise NotFound("Cần chọn mẫu KPI hoặc nhập danh sách KPI.")
    created = service.assign(db, user.company_id, cycle, body.employee_ids, kpis)
    db.commit()
    return AssignOut(assigned=len(created))


# ------------------------------------------------------------------ reviews
class ReviewOut(BaseModel):
    id: uuid.UUID
    cycle_id: uuid.UUID
    cycle_name: str
    employee_id: uuid.UUID
    employee_name: str
    kpis: list[dict[str, Any]]
    self_bullets: str
    manager_comment: str
    self_score: float | None
    manager_score: float | None
    ai_summary: dict[str, Any] | None
    status: str


def review_out(r: PerformanceReview, cycle_name: str, employee_name: str) -> ReviewOut:
    return ReviewOut(
        id=r.id,
        cycle_id=r.cycle_id,
        cycle_name=cycle_name,
        employee_id=r.employee_id,
        employee_name=employee_name,
        kpis=r.kpis,
        self_bullets=r.self_bullets,
        manager_comment=r.manager_comment,
        self_score=r.self_score,
        manager_score=r.manager_score,
        ai_summary=r.ai_summary,
        status=r.status,
    )


def _out(db: Session, r: PerformanceReview) -> ReviewOut:
    c = service.get_cycle(db, r.company_id, r.cycle_id)
    e = db.get(Employee, r.employee_id)
    return review_out(r, c.name, e.full_name if e else "")


@router.get("/cycles/{cycle_id}/reviews")
def cycle_reviews(cycle_id: uuid.UUID, db: DbDep, user: ManagerDep) -> list[ReviewOut]:
    cycle = service.get_cycle(db, user.company_id, cycle_id)
    return [
        review_out(r, cycle.name, e.full_name)
        for r, e in service.reviews_for_cycle(db, user, cycle_id)
    ]


@router.get("/my-reviews")
def my_reviews(db: DbDep, user: UserDep) -> list[ReviewOut]:
    me = db.get(Employee, user.employee_id) if user.employee_id else None
    return [
        review_out(r, c.name, me.full_name if me else "") for r, c in service.my_reviews(db, user)
    ]


@router.get("/reviews/{review_id}")
def get_review(review_id: uuid.UUID, db: DbDep, user: UserDep) -> ReviewOut:
    return _out(db, service.view_review(db, user, review_id))


class SelfIn(BaseModel):
    bullets: str = Field(max_length=5000)
    scores: dict[int, Annotated[int, Field(ge=1, le=5)]] = Field(default_factory=dict)


@router.put("/reviews/{review_id}/self")
def self_assess(review_id: uuid.UUID, body: SelfIn, db: DbDep, user: UserDep) -> ReviewOut:
    r = service.view_review(db, user, review_id)
    service.submit_self(db, user, r, body.bullets, body.scores)
    db.commit()
    return _out(db, r)


class ManagerIn(BaseModel):
    comment: str = Field(max_length=5000)
    scores: dict[int, Annotated[int, Field(ge=1, le=5)]] = Field(default_factory=dict)


@router.put("/reviews/{review_id}/manager")
def manager_assess(review_id: uuid.UUID, body: ManagerIn, db: DbDep, user: ManagerDep) -> ReviewOut:
    r = service.view_review(db, user, review_id)
    if r.employee_id == user.employee_id and user.role == "manager":
        raise Forbidden("Bạn không thể tự chấm điểm cho chính mình.")
    service.submit_manager(db, r, body.comment, body.scores)
    db.commit()
    return _out(db, r)


@router.post("/reviews/{review_id}/summarize")
def summarize(review_id: uuid.UUID, db: DbDep, user: ManagerDep) -> ReviewOut:
    r = service.view_review(db, user, review_id)
    service.summarize(db, r)
    db.commit()
    return _out(db, r)
