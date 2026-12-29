"""KPI templates, review cycles, reviews and the AI consolidated review."""

import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.client import CallContext, complete_json
from app.errors import Conflict, DomainError, Forbidden, NotFound
from app.features.employees.service import get_employee
from app.features.performance.models import (
    PerformanceCycle,
    PerformanceReview,
    PerformanceTemplate,
)
from app.models import Employee, User
from app.modules.redact import redact

SCORE_MIN, SCORE_MAX = 1, 5


class Kpi(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    weight: int = Field(ge=1, le=100)
    measure: str = Field(default="", max_length=500)
    target: str = Field(default="", max_length=300)


class KpiSuggestion(BaseModel):
    kpis: list[Kpi] = Field(min_length=3, max_length=10)


class AiReview(BaseModel):
    strengths: list[str] = Field(min_length=1, max_length=8)
    improvements: list[str] = Field(min_length=1, max_length=8)
    overall: str = Field(max_length=2000)


SUGGEST_SYSTEM = (
    "You design KPIs for small Vietnamese companies. Given an industry and a job title, return "
    'JSON {"kpis": [{"name", "weight", "measure", "target"}]} with 5 to 7 practical KPIs. '
    "Weights are integers that sum to 100. 'measure' says how to measure it, 'target' is a "
    "realistic target. Write all text in Vietnamese. Return JSON only."
)
REVIEW_SYSTEM = (
    "You write a consolidated performance review for one employee in a small Vietnamese company, "
    "based only on the KPI list, the employee's self-assessment bullets and the manager's comment. "
    'Return JSON {"strengths": [..], "improvements": [..], "overall": ".."}. '
    "Do not invent facts that are not in the input. Placeholders such as [NAME] stand for "
    "removed personal data: keep them out of the output and write 'nhân viên' instead. "
    "Write in Vietnamese. Return JSON only."
)


def normalize_weights(kpis: list[Kpi]) -> list[dict[str, Any]]:
    """Scale weights so they sum to exactly 100 (largest remainder)."""
    total = sum(k.weight for k in kpis)
    raw = [k.weight * 100 / total for k in kpis]
    floors = [int(r) for r in raw]
    order = sorted(range(len(kpis)), key=lambda i: raw[i] - floors[i], reverse=True)
    for i in order[: 100 - sum(floors)]:
        floors[i] += 1
    return [{**k.model_dump(), "weight": w} for k, w in zip(kpis, floors, strict=True)]


def suggest_kpis(
    db: Session, company_id: uuid.UUID, industry: str, job_title: str
) -> list[dict[str, Any]]:
    user_msg = f"Industry: {redact(industry).text}\nJob title: {redact(job_title).text}"
    ctx = CallContext(db=db, company_id=company_id, ref_id=None, purpose="performance_kpi_suggest")
    out, _model = complete_json(ctx, SUGGEST_SYSTEM, user_msg, KpiSuggestion)
    return normalize_weights(out.kpis)


def get_template(db: Session, company_id: uuid.UUID, template_id: uuid.UUID) -> PerformanceTemplate:
    t = db.scalar(
        select(PerformanceTemplate).where(
            PerformanceTemplate.id == template_id, PerformanceTemplate.company_id == company_id
        )
    )
    if t is None:
        raise NotFound("Không tìm thấy mẫu KPI.")
    return t


def get_cycle(db: Session, company_id: uuid.UUID, cycle_id: uuid.UUID) -> PerformanceCycle:
    c = db.scalar(
        select(PerformanceCycle).where(
            PerformanceCycle.id == cycle_id, PerformanceCycle.company_id == company_id
        )
    )
    if c is None:
        raise NotFound("Không tìm thấy kỳ đánh giá.")
    return c


def get_review(db: Session, company_id: uuid.UUID, review_id: uuid.UUID) -> PerformanceReview:
    r = db.scalar(
        select(PerformanceReview).where(
            PerformanceReview.id == review_id, PerformanceReview.company_id == company_id
        )
    )
    if r is None:
        raise NotFound("Không tìm thấy bản đánh giá.")
    return r


def assign(
    db: Session,
    company_id: uuid.UUID,
    cycle: PerformanceCycle,
    employee_ids: list[uuid.UUID],
    kpis: list[dict[str, Any]],
) -> list[PerformanceReview]:
    """Give the KPI set to each employee. Employees already in the cycle are skipped."""
    if cycle.status != "open":
        raise DomainError("Kỳ đánh giá đã đóng.", code="cycle_closed")
    created: list[PerformanceReview] = []
    for eid in dict.fromkeys(employee_ids):
        get_employee(db, company_id, eid)
        exists = db.scalar(
            select(PerformanceReview.id).where(
                PerformanceReview.cycle_id == cycle.id, PerformanceReview.employee_id == eid
            )
        )
        if exists:
            continue
        r = PerformanceReview(
            company_id=company_id,
            cycle_id=cycle.id,
            employee_id=eid,
            kpis=[{**k, "self_score": None, "manager_score": None} for k in kpis],
        )
        db.add(r)
        created.append(r)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("Nhân viên đã được giao KPI trong kỳ này.") from exc
    return created


def weighted_score(kpis: list[dict[str, Any]], key: str) -> float | None:
    scored = [(k["weight"], k[key]) for k in kpis if k.get(key) is not None]
    total = sum(w for w, _ in scored)
    if not scored or total == 0:
        return None
    return float(round(sum(w * s for w, s in scored) / total, 2))


def can_view(db: Session, user: User, review: PerformanceReview) -> bool:
    if user.role in ("hr", "owner"):
        return True
    if user.employee_id is None:
        return False
    if review.employee_id == user.employee_id:
        return True
    if user.role == "manager":
        emp = db.get(Employee, review.employee_id)
        return emp is not None and emp.manager_id == user.employee_id
    return False


def view_review(db: Session, user: User, review_id: uuid.UUID) -> PerformanceReview:
    """Fetch a review the user may see. Others get 404, not 403."""
    r = get_review(db, user.company_id, review_id)
    if not can_view(db, user, r):
        raise NotFound("Không tìm thấy bản đánh giá.")
    return r


def _check_scores(scores: dict[int, int], kpi_count: int) -> None:
    for idx, val in scores.items():
        if not 0 <= idx < kpi_count:
            raise DomainError("Chỉ tiêu KPI không tồn tại.", code="bad_kpi_index")
        if not SCORE_MIN <= val <= SCORE_MAX:
            raise DomainError(f"Điểm phải từ {SCORE_MIN} đến {SCORE_MAX}.", code="bad_score")


def _apply_scores(review: PerformanceReview, key: str, scores: dict[int, int]) -> None:
    _check_scores(scores, len(review.kpis))
    kpis = [dict(k) for k in review.kpis]
    for idx, val in scores.items():
        kpis[idx][key] = val
    review.kpis = kpis


def submit_self(
    db: Session, user: User, review: PerformanceReview, bullets: str, scores: dict[int, int]
) -> None:
    if user.employee_id != review.employee_id:
        raise Forbidden("Chỉ nhân viên được đánh giá mới tự đánh giá.")
    if get_cycle(db, review.company_id, review.cycle_id).status != "open":
        raise DomainError("Kỳ đánh giá đã đóng.", code="cycle_closed")
    _apply_scores(review, "self_score", scores)
    review.self_bullets = bullets.strip()
    review.self_score = weighted_score(review.kpis, "self_score")
    if review.status == "assigned":
        review.status = "self_done"
    db.flush()


def submit_manager(
    db: Session, review: PerformanceReview, comment: str, scores: dict[int, int]
) -> None:
    if get_cycle(db, review.company_id, review.cycle_id).status != "open":
        raise DomainError("Kỳ đánh giá đã đóng.", code="cycle_closed")
    _apply_scores(review, "manager_score", scores)
    review.manager_comment = comment.strip()
    review.manager_score = weighted_score(review.kpis, "manager_score")
    review.status = "manager_done"
    db.flush()


def summarize(db: Session, review: PerformanceReview) -> dict[str, Any]:
    """AI consolidated review. Free text is redacted and the employee's name removed first."""
    if not review.self_bullets.strip() and not review.manager_comment.strip():
        raise DomainError("Cần có tự đánh giá hoặc nhận xét của quản lý trước.", code="no_input")
    emp = db.get(Employee, review.employee_id)

    def clean(text: str) -> str:
        out = redact(text).text
        if emp is not None and emp.full_name.strip():
            out = out.replace(emp.full_name, "[NAME]")
        return out

    lines = [
        f"- {k['name']} (weight {k['weight']}%, target: {k.get('target', '')}) "
        f"self={k.get('self_score')} manager={k.get('manager_score')}"
        for k in review.kpis
    ]
    user_msg = (
        "KPIs (scores 1-5):\n"
        + "\n".join(lines)
        + f"\n\nSelf-assessment:\n{clean(review.self_bullets)}"
        + f"\n\nManager comment:\n{clean(review.manager_comment)}"
    )
    ctx = CallContext(
        db=db, company_id=review.company_id, ref_id=review.id, purpose="performance_review"
    )
    out, _model = complete_json(ctx, REVIEW_SYSTEM, user_msg, AiReview)
    review.ai_summary = out.model_dump()
    db.flush()
    return review.ai_summary


def reviews_for_cycle(
    db: Session, user: User, cycle_id: uuid.UUID
) -> list[tuple[PerformanceReview, Employee]]:
    get_cycle(db, user.company_id, cycle_id)
    stmt = (
        select(PerformanceReview, Employee)
        .join(Employee, Employee.id == PerformanceReview.employee_id)
        .where(
            PerformanceReview.company_id == user.company_id, PerformanceReview.cycle_id == cycle_id
        )
        .order_by(Employee.full_name)
    )
    if user.role == "manager":
        stmt = stmt.where(Employee.manager_id == user.employee_id)
    return [(r, e) for r, e in db.execute(stmt).all()]


def my_reviews(db: Session, user: User) -> list[tuple[PerformanceReview, PerformanceCycle]]:
    if user.employee_id is None:
        return []
    stmt = (
        select(PerformanceReview, PerformanceCycle)
        .join(PerformanceCycle, PerformanceCycle.id == PerformanceReview.cycle_id)
        .where(
            PerformanceReview.company_id == user.company_id,
            PerformanceReview.employee_id == user.employee_id,
        )
        .order_by(PerformanceCycle.start_date.desc())
    )
    return [(r, c) for r, c in db.execute(stmt).all()]


def validate_period(start: date, end: date) -> None:
    if end < start:
        raise DomainError("Ngày kết thúc phải sau ngày bắt đầu.", code="bad_period")
