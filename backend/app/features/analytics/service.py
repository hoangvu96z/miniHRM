"""HR dashboard, turnover-risk rules and anonymous pulse surveys.

Other features' tables (attendance, leave, contracts) may not exist yet, so they are read
read-only and only when the table and the columns we need are present.
Assumed shapes (all with company_id):
  attendance_records(employee_id, work_date, late_minutes)
  leave_requests(employee_id, start_date, end_date, days, status)
  contracts(employee_id, end_date)
"""

import random
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy import TableClause, column, func, inspect, select, table
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.client import CallContext, complete_json
from app.errors import Conflict, DomainError, Forbidden, NotFound
from app.features.analytics.models import PulseParticipation, PulseResponse, PulseSurvey
from app.features.performance.models import PerformanceReview
from app.models import Employee, User
from app.modules.redact import redact

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MIN_RESPONSES = 3
MAX_QUESTIONS = 5
LOW_REVIEW_SCORE = 2.5
CONTRACT_WINDOW_DAYS = 30
SINGLE_DAY_LEAVE_MIN = 3
LATE_MIN_COUNT = 3

ATTENDANCE = ("attendance_records", ("company_id", "employee_id", "work_date", "late_minutes"))
LEAVE = (
    "leave_requests",
    ("company_id", "employee_id", "start_date", "end_date", "days", "status"),
)
CONTRACTS = ("contracts", ("company_id", "employee_id", "end_date"))


def today_vn() -> date:
    return datetime.now(TZ).date()


def _optional_table(db: Session, spec: tuple[str, tuple[str, ...]]) -> TableClause | None:
    name, cols = spec
    insp = inspect(db.get_bind())
    if not insp.has_table(name):
        return None
    existing = {c["name"] for c in insp.get_columns(name)}
    if not set(cols) <= existing:
        return None
    return table(name, *[column(c) for c in cols])


def last_months(n: int, today: date) -> list[str]:
    y, m = today.year, today.month
    out: list[str] = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out[::-1]


def month_start(ym: str) -> date:
    return date(int(ym[:4]), int(ym[5:7]), 1)


# ------------------------------------------------------------------ dashboard
def dashboard(db: Session, company_id: uuid.UUID, today: date | None = None) -> dict[str, Any]:
    today = today or today_vn()
    emps = list(db.scalars(select(Employee).where(Employee.company_id == company_id)))
    by_status = Counter(e.status for e in emps)
    present = [e for e in emps if e.status != "inactive"]
    by_dept = Counter((e.department or "Chưa phân phòng") for e in present)

    months12 = last_months(12, today)
    joins = Counter(e.join_date.strftime("%Y-%m") for e in emps if e.join_date)
    leaves: Counter[str] = Counter()
    for e in emps:
        raw = (e.extra or {}).get("leave_date")
        if e.status == "inactive" and isinstance(raw, str) and len(raw) >= 7:
            leaves[raw[:7]] += 1

    months6 = last_months(6, today)
    since6 = month_start(months6[0])

    late_trend: list[dict[str, Any]] | None = None
    att = _optional_table(db, ATTENDANCE)
    if att is not None:
        ym = func.to_char(att.c.work_date, "YYYY-MM")
        rows = db.execute(
            select(ym, func.count(), func.count(func.distinct(att.c.employee_id)))
            .where(
                att.c.company_id == company_id, att.c.late_minutes > 0, att.c.work_date >= since6
            )
            .group_by(ym)
        ).all()
        data = {r[0]: (int(r[1]), int(r[2])) for r in rows}
        late_trend = [
            {
                "month": m,
                "late_count": data.get(m, (0, 0))[0],
                "late_employees": data.get(m, (0, 0))[1],
            }
            for m in months6
        ]

    leave_usage: list[dict[str, Any]] | None = None
    lv = _optional_table(db, LEAVE)
    if lv is not None:
        ym = func.to_char(lv.c.start_date, "YYYY-MM")
        rows = db.execute(
            select(ym, func.coalesce(func.sum(lv.c.days), 0), func.count())
            .where(
                lv.c.company_id == company_id, lv.c.status != "rejected", lv.c.start_date >= since6
            )
            .group_by(ym)
        ).all()
        data2 = {r[0]: (float(r[1]), int(r[2])) for r in rows}
        leave_usage = [
            {"month": m, "days": data2.get(m, (0.0, 0))[0], "requests": data2.get(m, (0.0, 0))[1]}
            for m in months6
        ]

    return {
        "headcount": len(present),
        "by_status": dict(by_status),
        "by_department": [{"department": d, "count": c} for d, c in by_dept.most_common()],
        "joins_leaves": [
            {"month": m, "joins": joins.get(m, 0), "leaves": leaves.get(m, 0)} for m in months12
        ],
        "late_trend": late_trend,
        "leave_usage": leave_usage,
        "available": {"attendance": att is not None, "leave": lv is not None},
    }


# ------------------------------------------------------------------ turnover risk
def turnover_risks(
    db: Session, company_id: uuid.UUID, today: date | None = None
) -> list[dict[str, Any]]:
    """Rule-based flags. Every flag carries the reasons that triggered it."""
    today = today or today_vn()
    emps = {
        e.id: e
        for e in db.scalars(
            select(Employee).where(
                Employee.company_id == company_id, Employee.status.in_(("active", "probation"))
            )
        )
    }
    reasons: dict[uuid.UUID, list[str]] = defaultdict(list)
    cur_m, prev_m = last_months(2, today)[::-1]

    att = _optional_table(db, ATTENDANCE)
    if att is not None:
        ym = func.to_char(att.c.work_date, "YYYY-MM")
        rows = db.execute(
            select(att.c.employee_id, ym, func.count())
            .where(
                att.c.company_id == company_id,
                att.c.late_minutes > 0,
                att.c.work_date >= month_start(prev_m),
            )
            .group_by(att.c.employee_id, ym)
        ).all()
        late: dict[uuid.UUID, dict[str, int]] = defaultdict(dict)
        for eid, m, n in rows:
            late[eid][m] = int(n)
        for eid, counts in late.items():
            cur, prev = counts.get(cur_m, 0), counts.get(prev_m, 0)
            if eid in emps and cur >= LATE_MIN_COUNT and cur >= 2 * prev:
                reasons[eid].append(
                    f"Đi muộn {cur} lần tháng này, tháng trước {prev} lần (tăng từ 2 lần trở lên)."
                )

    lv = _optional_table(db, LEAVE)
    if lv is not None:
        rows2 = db.execute(
            select(lv.c.employee_id, func.count())
            .where(
                lv.c.company_id == company_id,
                lv.c.status != "rejected",
                lv.c.start_date == lv.c.end_date,
                lv.c.start_date >= today - timedelta(days=60),
            )
            .group_by(lv.c.employee_id)
        ).all()
        for eid, n in rows2:
            if eid in emps and n >= SINGLE_DAY_LEAVE_MIN:
                reasons[eid].append(f"Xin nghỉ lẻ 1 ngày {n} lần trong 60 ngày qua.")

    ct = _optional_table(db, CONTRACTS)
    if ct is not None:
        rows3 = db.execute(
            select(ct.c.employee_id, func.max(ct.c.end_date))
            .where(ct.c.company_id == company_id)
            .group_by(ct.c.employee_id)
        ).all()
        for eid, end in rows3:
            if (
                eid in emps
                and end is not None
                and today <= end <= today + timedelta(days=CONTRACT_WINDOW_DAYS)
            ):
                reasons[eid].append(f"Hợp đồng hết hạn ngày {end.strftime('%d/%m/%Y')}.")

    latest = db.execute(
        select(PerformanceReview.employee_id, PerformanceReview.manager_score)
        .where(
            PerformanceReview.company_id == company_id, PerformanceReview.manager_score.is_not(None)
        )
        .order_by(PerformanceReview.employee_id, PerformanceReview.updated_at.desc())
        .ext(distinct_on(PerformanceReview.employee_id))
    ).all()
    for eid, score in latest:
        if eid in emps and score is not None and score < LOW_REVIEW_SCORE:
            reasons[eid].append(f"Điểm đánh giá gần nhất thấp ({score:.1f}/5).")

    out: list[dict[str, Any]] = [
        {
            "employee_id": eid,
            "employee_name": emps[eid].full_name,
            "department": emps[eid].department,
            "level": "high" if len(rs) >= 3 else "medium" if len(rs) == 2 else "low",
            "reasons": rs,
        }
        for eid, rs in reasons.items()
        if eid in emps
    ]
    out.sort(key=lambda r: (-len(list(r["reasons"])), str(r["employee_name"])))
    return out


# ------------------------------------------------------------------ pulse surveys
class ThemeOut(BaseModel):
    theme: str = Field(min_length=1, max_length=200)
    count: int = Field(ge=0)


class ThemesOut(BaseModel):
    themes: list[ThemeOut] = Field(min_length=1, max_length=8)


THEMES_SYSTEM = (
    "You summarize anonymous employee feedback for a small Vietnamese company. Group the numbered "
    'answers into at most 6 themes. Return JSON {"themes": [{"theme": "<short Vietnamese '
    'label>", "count": <number of answers in this theme>}]}. An answer may belong to one theme '
    "only. Do not quote answers and do not guess who wrote them. Return JSON only."
)


def get_survey(db: Session, company_id: uuid.UUID, survey_id: uuid.UUID) -> PulseSurvey:
    s = db.scalar(
        select(PulseSurvey).where(PulseSurvey.id == survey_id, PulseSurvey.company_id == company_id)
    )
    if s is None:
        raise NotFound("Không tìm thấy khảo sát.")
    return s


def create_survey(
    db: Session, company_id: uuid.UUID, title: str, questions: list[tuple[str, str]]
) -> PulseSurvey:
    if not 1 <= len(questions) <= MAX_QUESTIONS:
        raise DomainError(f"Khảo sát cần từ 1 đến {MAX_QUESTIONS} câu hỏi.", code="bad_questions")
    qs = [
        {"id": f"q{i + 1}", "text": text.strip(), "kind": kind}
        for i, (text, kind) in enumerate(questions)
    ]
    if any(not q["text"] for q in qs):
        raise DomainError("Câu hỏi không được để trống.", code="bad_questions")
    s = PulseSurvey(company_id=company_id, title=title, questions=qs)
    db.add(s)
    db.flush()
    return s


def respond(db: Session, user: User, survey: PulseSurvey, answers: list[dict[str, Any]]) -> None:
    """Store an anonymous response. The response row never references the employee."""
    if user.employee_id is None:
        raise Forbidden("Tài khoản chưa gắn với hồ sơ nhân viên nên không thể tham gia khảo sát.")
    if survey.status != "open":
        raise DomainError("Khảo sát đã đóng.", code="survey_closed")
    by_id = {a["question_id"]: a for a in answers}
    clean: list[dict[str, Any]] = []
    for q in survey.questions:
        a = by_id.get(q["id"], {})
        if q["kind"] == "scale":
            v = a.get("value")
            if not isinstance(v, int) or not 1 <= v <= 5:
                raise DomainError(
                    "Hãy chọn điểm từ 1 đến 5 cho mọi câu hỏi chấm điểm.", code="bad_answer"
                )
            clean.append({"question_id": q["id"], "value": v, "text": ""})
        else:
            clean.append(
                {"question_id": q["id"], "value": None, "text": str(a.get("text") or "")[:2000]}
            )
    if set(by_id) - {q["id"] for q in survey.questions}:
        raise DomainError("Có câu hỏi không thuộc khảo sát này.", code="bad_answer")
    try:
        with db.begin_nested():
            db.add(
                PulseParticipation(
                    survey_id=survey.id, employee_id=user.employee_id, company_id=user.company_id
                )
            )
            db.flush()
    except IntegrityError:
        raise Conflict("Bạn đã tham gia khảo sát này rồi.", code="already_voted") from None
    db.add(PulseResponse(company_id=survey.company_id, survey_id=survey.id, answers=clean))
    db.flush()


def response_count(db: Session, survey: PulseSurvey) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(PulseResponse)
            .where(
                PulseResponse.survey_id == survey.id, PulseResponse.company_id == survey.company_id
            )
        )
        or 0
    )


def results(db: Session, survey: PulseSurvey) -> dict[str, Any]:
    n = response_count(db, survey)
    base: dict[str, Any] = {"response_count": n, "min_responses": MIN_RESPONSES}
    if n < MIN_RESPONSES:
        return {**base, "hidden": True, "scales": [], "text_answers": 0, "summary": None}
    rows = list(
        db.scalars(
            select(PulseResponse).where(
                PulseResponse.survey_id == survey.id, PulseResponse.company_id == survey.company_id
            )
        )
    )
    scales: list[dict[str, Any]] = []
    text_total = 0
    for q in survey.questions:
        vals = [
            a["value"]
            for r in rows
            for a in r.answers
            if a["question_id"] == q["id"] and a["value"]
        ]
        if q["kind"] == "scale":
            dist = Counter(vals)
            scales.append(
                {
                    "question_id": q["id"],
                    "text": q["text"],
                    "average": round(sum(vals) / len(vals), 2) if vals else None,
                    "distribution": {str(k): dist.get(k, 0) for k in range(1, 6)},
                }
            )
        else:
            text_total += sum(
                1
                for r in rows
                for a in r.answers
                if a["question_id"] == q["id"] and str(a["text"]).strip()
            )
    return {
        **base,
        "hidden": False,
        "scales": scales,
        "text_answers": text_total,
        "summary": survey.summary,
    }


def summarize(db: Session, survey: PulseSurvey) -> dict[str, Any]:
    if response_count(db, survey) < MIN_RESPONSES:
        raise DomainError(
            f"Cần ít nhất {MIN_RESPONSES} phản hồi để xem kết quả.", code="too_few_responses"
        )
    text_ids = {q["id"] for q in survey.questions if q["kind"] == "text"}
    rows = db.scalars(
        select(PulseResponse).where(
            PulseResponse.survey_id == survey.id, PulseResponse.company_id == survey.company_id
        )
    )
    texts = [
        redact(str(a["text"])).text.strip()
        for r in rows
        for a in r.answers
        if a["question_id"] in text_ids and str(a["text"]).strip()
    ]
    if len(texts) < MIN_RESPONSES:
        raise DomainError("Chưa đủ ý kiến tự do để tóm tắt.", code="too_few_texts")
    random.shuffle(texts)  # drop any ordering that could hint at who wrote what
    user_msg = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
    ctx = CallContext(
        db=db, company_id=survey.company_id, ref_id=survey.id, purpose="pulse_summary"
    )
    out, _model = complete_json(ctx, THEMES_SYSTEM, user_msg, ThemesOut)
    n = len(texts)
    themes = [
        {"theme": t.theme, "count": min(t.count, n), "percent": round(min(t.count, n) * 100 / n)}
        for t in out.themes
    ]
    survey.summary = {"themes": themes, "text_answers": n}
    db.flush()
    return survey.summary
