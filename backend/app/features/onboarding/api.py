import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.deps import DbDep, HrDep, ManagerDep, UserDep
from app.features.employees.service import get_employee
from app.features.onboarding import service
from app.features.onboarding.models import OnboardingItem, OnboardingPlan, OnboardingTemplate
from app.features.onboarding.service import TemplateItem

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


# ---------- templates ----------


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    job_title: str = Field(default="", max_length=200)
    items: list[TemplateItem] = Field(max_length=60)


class TemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    job_title: str
    items: list[TemplateItem]


def _tpl_out(t: OnboardingTemplate) -> TemplateOut:
    return TemplateOut(
        id=t.id, name=t.name, job_title=t.job_title, items=[TemplateItem(**i) for i in t.items]
    )


@router.get("/templates")
def list_templates(db: DbDep, user: HrDep) -> list[TemplateOut]:
    return [_tpl_out(t) for t in service.list_templates(db, user.company_id)]


@router.post("/templates", status_code=201)
def create_template(body: TemplateIn, db: DbDep, user: HrDep) -> TemplateOut:
    t = service.save_template(
        db, user.company_id, **body.model_dump(exclude={"items"}), items=body.items
    )
    db.commit()
    return _tpl_out(t)


@router.put("/templates/{template_id}")
def update_template(
    template_id: uuid.UUID, body: TemplateIn, db: DbDep, user: HrDep
) -> TemplateOut:
    t = service.get_template(db, user.company_id, template_id)
    service.save_template(
        db, user.company_id, name=body.name, job_title=body.job_title, items=body.items, template=t
    )
    db.commit()
    return _tpl_out(t)


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(template_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    db.delete(service.get_template(db, user.company_id, template_id))
    db.commit()


class SuggestIn(BaseModel):
    job_title: str = Field(min_length=1, max_length=200)


@router.post("/templates/suggest")
def suggest(body: SuggestIn, db: DbDep, user: HrDep) -> list[TemplateItem]:
    return service.suggest_items(db, user.company_id, body.job_title)


# ---------- plans ----------


class PlanIn(BaseModel):
    employee_id: uuid.UUID
    template_id: uuid.UUID
    start_date: date


class ItemOut(BaseModel):
    id: uuid.UUID
    day: int
    title: str
    description: str
    owner: str
    done_at: datetime | None
    signed_off_at: datetime | None


class PlanOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    template_name: str
    start_date: date
    total: int
    done: int
    signed_off: int
    items: list[ItemOut] = []


def _item_out(i: OnboardingItem) -> ItemOut:
    return ItemOut(
        id=i.id,
        day=i.day,
        title=i.title,
        description=i.description,
        owner=i.owner,
        done_at=i.done_at,
        signed_off_at=i.signed_off_at,
    )


def _plan_out(db: DbDep, p: OnboardingPlan, with_items: bool) -> PlanOut:
    items = service.plan_items(db, p)
    emp = get_employee(db, p.company_id, p.employee_id)
    return PlanOut(
        id=p.id,
        employee_id=p.employee_id,
        employee_name=emp.full_name,
        template_name=p.template_name,
        start_date=p.start_date,
        **service.progress(items),
        items=[_item_out(i) for i in items] if with_items else [],
    )


@router.post("/plans", status_code=201)
def create_plan(body: PlanIn, db: DbDep, user: HrDep) -> PlanOut:
    p = service.create_plan(db, user.company_id, **body.model_dump())
    db.commit()
    return _plan_out(db, p, True)


@router.get("/plans")
def list_plans(db: DbDep, user: ManagerDep) -> list[PlanOut]:
    return [_plan_out(db, p, False) for p in service.list_plans(db, user)]


@router.get("/plans/mine")
def my_plans(db: DbDep, user: UserDep) -> list[PlanOut]:
    return [_plan_out(db, p, True) for p in service.my_plans(db, user)]


@router.get("/plans/{plan_id}")
def get_plan(plan_id: uuid.UUID, db: DbDep, user: UserDep) -> PlanOut:
    return _plan_out(db, service.get_plan(db, user, plan_id), True)


# ---------- items ----------


class DoneIn(BaseModel):
    done: bool


class SignIn(BaseModel):
    signed: bool = True


@router.post("/items/{item_id}/done")
def set_done(item_id: uuid.UUID, body: DoneIn, db: DbDep, user: UserDep) -> ItemOut:
    i = service.set_done(db, user, item_id, body.done)
    db.commit()
    return _item_out(i)


@router.post("/items/{item_id}/signoff")
def sign_off(item_id: uuid.UUID, body: SignIn, db: DbDep, user: ManagerDep) -> ItemOut:
    i = service.sign_off(db, user, item_id, body.signed)
    db.commit()
    return _item_out(i)


_ = Annotated, Query  # keep imports minimal-lint friendly
