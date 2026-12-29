"""7-day onboarding: templates, plans per employee, ticking, manager sign-off, daily reminders."""

import json
import uuid
from datetime import UTC, date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import CallContext, complete_json
from app.errors import Conflict, Forbidden, NotFound
from app.features.employees.service import get_employee
from app.features.notifications.service import notify
from app.features.onboarding.models import OnboardingItem, OnboardingPlan, OnboardingTemplate
from app.models import Employee, User
from app.modules.scheduler import today_vn

Owner = Literal["employee", "manager"]
DAYS = 7


class TemplateItem(BaseModel):
    day: int = Field(ge=1, le=DAYS)
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=1000)
    owner: Owner = "employee"


class Suggestion(BaseModel):
    items: list[TemplateItem] = Field(min_length=1, max_length=40)


SYSTEM_PROMPT = (
    "Bạn là chuyên gia nhân sự. Hãy gợi ý checklist onboarding 7 ngày bằng tiếng Việt cho nhân "
    "viên mới theo chức danh. Mỗi mục có day (1-7), title ngắn gọn, description một câu, "
    'owner là "employee" (nhân viên mới tự làm) hoặc "manager" (quản lý làm). '
    "Khoảng 12-20 mục, rải đều các ngày, ngày 1 gồm giới thiệu, nhận thiết bị, tài khoản. "
    'Trả về JSON: {"items": [{"day": 1, "title": "...", "description": "...", '
    '"owner": "employee"}]}.'
)


def suggest_items(db: Session, company_id: uuid.UUID, job_title: str) -> list[TemplateItem]:
    ctx = CallContext(db=db, company_id=company_id, ref_id=None, purpose="onboarding")
    out, _ = complete_json(
        ctx, SYSTEM_PROMPT, json.dumps({"job_title": job_title}, ensure_ascii=False), Suggestion
    )
    return sorted(out.items, key=lambda i: i.day)


# ---------- templates ----------


def get_template(db: Session, company_id: uuid.UUID, template_id: uuid.UUID) -> OnboardingTemplate:
    t = db.scalar(
        select(OnboardingTemplate).where(
            OnboardingTemplate.id == template_id, OnboardingTemplate.company_id == company_id
        )
    )
    if t is None:
        raise NotFound("Không tìm thấy mẫu checklist.")
    return t


def list_templates(db: Session, company_id: uuid.UUID) -> list[OnboardingTemplate]:
    return list(
        db.scalars(
            select(OnboardingTemplate)
            .where(OnboardingTemplate.company_id == company_id)
            .order_by(OnboardingTemplate.created_at.desc())
            .limit(200)
        )
    )


def save_template(
    db: Session,
    company_id: uuid.UUID,
    *,
    name: str,
    job_title: str,
    items: list[TemplateItem],
    template: OnboardingTemplate | None = None,
) -> OnboardingTemplate:
    t = template or OnboardingTemplate(company_id=company_id)
    t.name = name
    t.job_title = job_title
    t.items = [i.model_dump() for i in items]
    db.add(t)
    db.flush()
    return t


# ---------- plans ----------


def create_plan(
    db: Session,
    company_id: uuid.UUID,
    *,
    employee_id: uuid.UUID,
    template_id: uuid.UUID,
    start_date: date,
) -> OnboardingPlan:
    emp = get_employee(db, company_id, employee_id)
    tpl = get_template(db, company_id, template_id)
    plan = OnboardingPlan(
        company_id=company_id, employee_id=emp.id, template_name=tpl.name, start_date=start_date
    )
    db.add(plan)
    db.flush()
    for it in tpl.items:
        db.add(
            OnboardingItem(
                company_id=company_id,
                plan_id=plan.id,
                day=it["day"],
                title=it["title"],
                description=it.get("description", ""),
                owner=it["owner"],
            )
        )
    db.flush()
    return plan


def get_plan(db: Session, user: User, plan_id: uuid.UUID) -> OnboardingPlan:
    """Plan visible to this user: HR/owner all; manager their reports; employee their own."""
    p = db.scalar(
        select(OnboardingPlan).where(
            OnboardingPlan.id == plan_id, OnboardingPlan.company_id == user.company_id
        )
    )
    if p is None or not _can_view(db, user, p):
        raise NotFound("Không tìm thấy kế hoạch onboarding.")
    return p


def _can_view(db: Session, user: User, plan: OnboardingPlan) -> bool:
    if user.role in ("hr", "owner"):
        return True
    if user.employee_id is None:
        return False
    if plan.employee_id == user.employee_id:
        return True
    if user.role == "manager":
        emp = db.get(Employee, plan.employee_id)
        return emp is not None and emp.manager_id == user.employee_id
    return False


def list_plans(db: Session, user: User) -> list[OnboardingPlan]:
    stmt = select(OnboardingPlan).where(OnboardingPlan.company_id == user.company_id)
    if user.role == "manager":
        stmt = stmt.join(Employee, Employee.id == OnboardingPlan.employee_id).where(
            Employee.manager_id == user.employee_id
        )
    return list(db.scalars(stmt.order_by(OnboardingPlan.created_at.desc()).limit(200)))


def my_plans(db: Session, user: User) -> list[OnboardingPlan]:
    if user.employee_id is None:
        return []
    return list(
        db.scalars(
            select(OnboardingPlan)
            .where(
                OnboardingPlan.company_id == user.company_id,
                OnboardingPlan.employee_id == user.employee_id,
            )
            .order_by(OnboardingPlan.start_date.desc())
        )
    )


def plan_items(db: Session, plan: OnboardingPlan) -> list[OnboardingItem]:
    return list(
        db.scalars(
            select(OnboardingItem)
            .where(OnboardingItem.plan_id == plan.id, OnboardingItem.company_id == plan.company_id)
            .order_by(OnboardingItem.day, OnboardingItem.title)
        )
    )


def _item_and_plan(
    db: Session, user: User, item_id: uuid.UUID
) -> tuple[OnboardingItem, OnboardingPlan]:
    item = db.scalar(
        select(OnboardingItem).where(
            OnboardingItem.id == item_id, OnboardingItem.company_id == user.company_id
        )
    )
    if item is None:
        raise NotFound("Không tìm thấy mục checklist.")
    return item, get_plan(db, user, item.plan_id)


def set_done(db: Session, user: User, item_id: uuid.UUID, done: bool) -> OnboardingItem:
    item, plan = _item_and_plan(db, user, item_id)
    is_self = user.role == "employee" or (
        user.employee_id is not None and plan.employee_id == user.employee_id
    )
    if item.owner == "manager" and user.role == "employee":
        raise Forbidden("Mục này do quản lý thực hiện.")
    if item.owner == "employee" and not is_self and user.role not in ("hr", "owner", "manager"):
        raise Forbidden()
    if item.signed_off_at is not None:
        raise Conflict("Mục này đã được nghiệm thu, không thể thay đổi.")
    item.done_at = datetime.now(UTC) if done else None
    db.flush()
    return item


def sign_off(db: Session, user: User, item_id: uuid.UUID, signed: bool) -> OnboardingItem:
    if user.role == "employee":
        raise Forbidden()
    item, plan = _item_and_plan(db, user, item_id)
    if (
        user.employee_id is not None
        and plan.employee_id == user.employee_id
        and user.role == "manager"
    ):
        raise Forbidden("Bạn không thể tự nghiệm thu checklist của mình.")
    if signed:
        if item.done_at is None:
            raise Conflict("Mục này chưa được đánh dấu hoàn thành.")
        item.signed_off_at = datetime.now(UTC)
        item.signed_off_by = user.id
    else:
        item.signed_off_at = None
        item.signed_off_by = None
    db.flush()
    return item


# ---------- daily reminders ----------


def day_number(start: date, today: date) -> int:
    return (today - start).days + 1


def _manager_of(db: Session, emp: Employee) -> Employee | None:
    return db.get(Employee, emp.manager_id) if emp.manager_id else None


def send_daily(db: Session, company_id: uuid.UUID, today: date | None = None) -> int:
    """Notify the new hire and manager about today's open items. Once per plan/day/recipient."""
    today = today or today_vn()
    sent = 0
    plans = db.scalars(
        select(OnboardingPlan).where(
            OnboardingPlan.company_id == company_id,
            OnboardingPlan.start_date <= today,
            OnboardingPlan.start_date >= date.fromordinal(today.toordinal() - DAYS + 1),
        )
    )
    for plan in plans:
        day = day_number(plan.start_date, today)
        emp = db.get(Employee, plan.employee_id)
        if emp is None or emp.company_id != company_id:
            continue
        items = [i for i in plan_items(db, plan) if i.day == day and i.done_at is None]
        for owner, target in (("employee", emp), ("manager", _manager_of(db, emp))):
            mine = [i for i in items if i.owner == owner]
            if not mine or target is None:
                continue
            lines = "\n".join(f"- {i.title}" for i in mine)
            who = "Nhân viên mới" if owner == "manager" else "Bạn"
            body = (
                f"Checklist onboarding ngày {day}/{DAYS}"
                + (f" của {emp.full_name}" if owner == "manager" else "")
                + f":\n{lines}\n({who} hoàn thành rồi hãy đánh dấu trong miniHRM.)"
            )
            subject = f"Onboarding ngày {day}/{DAYS}"
            key = f"onboarding:{plan.id}:{day}:{owner}"
            if notify(
                db,
                company_id,
                channel="inapp",
                employee_id=target.id,
                subject=subject,
                body=body,
                dedupe_key=key + ":inapp",
            ):
                sent += 1
            if target.work_email:
                notify(
                    db,
                    company_id,
                    channel="email",
                    employee_id=target.id,
                    recipient=target.work_email,
                    subject=subject,
                    body=body,
                    dedupe_key=key + ":email",
                )
    return sent


def progress(items: list[OnboardingItem]) -> dict[str, Any]:
    return {
        "total": len(items),
        "done": sum(1 for i in items if i.done_at),
        "signed_off": sum(1 for i in items if i.signed_off_at),
    }
