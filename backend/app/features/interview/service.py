"""Interview preparation: questions from score gaps, schedules, message templates, offer letters."""

import io
import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import docx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.client import CallContext, complete_json
from app.errors import DomainError, NotFound
from app.features.employees.service import get_employee
from app.features.interview.models import (
    InterviewOffer,
    InterviewQuestionSet,
    InterviewSchedule,
    InterviewTemplate,
)
from app.features.notifications.service import notify
from app.models import Candidate, Company, Employee, Job, Score
from app.security import decrypt

VN = ZoneInfo("Asia/Ho_Chi_Minh")
GAP_SCORE = 6  # criteria scored at or below this count as gaps

DEFAULT_TEMPLATES: dict[str, tuple[str, str]] = {
    "invite_email": (
        "Thư mời phỏng vấn vị trí {vi_tri} - {cong_ty}",
        "Chào {ten_ung_vien},\n\n"
        "{cong_ty} xin mời bạn tham gia phỏng vấn vị trí {vi_tri}.\n"
        "Thời gian: {thoi_gian}\nĐịa điểm / link: {dia_diem}\n\n"
        "Vui lòng phản hồi để xác nhận lịch. Trân trọng cảm ơn.\n{cong_ty}",
    ),
    "invite_zalo": (
        "",
        "Chào {ten_ung_vien}, {cong_ty} mời bạn phỏng vấn vị trí {vi_tri} lúc {thoi_gian} "
        "tại {dia_diem}. Bạn vui lòng xác nhận giúp công ty nhé.",
    ),
    "offer_letter": (
        "Thư mời nhận việc - {vi_tri}",
        "Kính gửi {ten_ung_vien},\n\n"
        "{cong_ty} vui mừng thông báo bạn đã trúng tuyển vị trí {vi_tri}.\n"
        "Mức lương: {muc_luong}\nNgày nhận việc: {thoi_gian}\nĐịa điểm làm việc: {dia_diem}\n\n"
        "Vui lòng phản hồi xác nhận trước khi nhận việc. "
        "Chúng tôi rất mong được làm việc cùng bạn.\n\n"
        "Trân trọng,\n{cong_ty}",
    ),
}
KINDS = tuple(DEFAULT_TEMPLATES)


class _Question(BaseModel):
    criterion_id: str = ""
    question: str = Field(min_length=1, max_length=600)
    purpose: str = Field(default="", max_length=400)


class QuestionsOutput(BaseModel):
    questions: list[_Question] = Field(min_length=1, max_length=12)


SYSTEM_PROMPT = (
    "Bạn là chuyên gia tuyển dụng. Dựa trên vị trí, các tiêu chí ứng viên còn yếu và hồ sơ "
    "đã ẩn danh, hãy viết 5-8 câu hỏi phỏng vấn tiếng Việt, đi sâu vào các lỗ hổng đó. "
    "Mỗi câu hỏi có thể kiểm chứng bằng ví dụ thực tế. Không bịa thông tin về ứng viên. "
    'Trả về JSON: {"questions": [{"criterion_id": "...", "question": "...", "purpose": "..."}]}.'
)


# ---------- lookups (always scoped by company) ----------


def get_job(db: Session, company_id: uuid.UUID, job_id: uuid.UUID) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.company_id == company_id))
    if job is None:
        raise NotFound("Không tìm thấy vị trí tuyển dụng.")
    return job


def get_candidate(db: Session, company_id: uuid.UUID, candidate_id: uuid.UUID) -> Candidate:
    c = db.scalar(
        select(Candidate).where(Candidate.id == candidate_id, Candidate.company_id == company_id)
    )
    if c is None:
        raise NotFound("Không tìm thấy ứng viên.")
    return c


def candidate_name(c: Candidate) -> str:
    return decrypt(c.name_enc) or "Ứng viên"


def top_candidates(
    db: Session, company_id: uuid.UUID, job_id: uuid.UUID, limit: int
) -> list[tuple[Candidate, Score]]:
    get_job(db, company_id, job_id)
    rows = db.execute(
        select(Candidate, Score)
        .join(Score, Score.candidate_id == Candidate.id)
        .where(
            Candidate.company_id == company_id,
            Candidate.job_id == job_id,
            Score.company_id == company_id,
            Candidate.duplicate_of_id.is_(None),
        )
        .order_by(Score.total.desc())
        .limit(limit)
    ).all()
    return [(c, s) for c, s in rows]


# ---------- questions ----------


def gaps_of(breakdown: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = sorted(breakdown, key=lambda b: (b.get("score", 0), -b.get("weight", 0)))
    gaps = [b for b in ranked if b.get("score", 0) <= GAP_SCORE]
    return (gaps or ranked)[:5]


def generate_questions(
    db: Session, company_id: uuid.UUID, candidate_id: uuid.UUID
) -> InterviewQuestionSet:
    """One short LLM call. Only the anonymized profile and score gaps are sent."""
    cand = get_candidate(db, company_id, candidate_id)
    score = db.scalar(
        select(Score).where(Score.candidate_id == cand.id, Score.company_id == company_id)
    )
    if score is None:
        raise DomainError("Ứng viên này chưa được chấm điểm.", code="not_scored")
    job = get_job(db, company_id, cand.job_id)
    profile = {
        k: cand.profile.get(k)
        for k in ("headline", "total_years_experience", "skills", "languages", "experiences")
    }
    gaps = [
        {
            "criterion_id": g.get("criterion_id"),
            "criterion": g.get("name"),
            "score": g.get("score"),
            "reason": g.get("reason"),
        }
        for g in gaps_of(score.breakdown)
    ]
    import json

    user = (
        f"Vị trí: {job.title}\n"
        f"Tiêu chí còn yếu: {json.dumps(gaps, ensure_ascii=False)}\n"
        f"Hồ sơ ẩn danh: {json.dumps(profile, ensure_ascii=False)}"
    )
    ctx = CallContext(db=db, company_id=company_id, ref_id=cand.id, purpose="interview_q")
    out, model = complete_json(ctx, SYSTEM_PROMPT, user, QuestionsOutput)
    names = {g["criterion_id"]: g["criterion"] for g in gaps}
    items = [
        {
            "criterion_id": q.criterion_id,
            "criterion": names.get(q.criterion_id, ""),
            "question": q.question,
            "purpose": q.purpose,
        }
        for q in out.questions
    ]
    stmt = insert(InterviewQuestionSet).values(
        company_id=company_id, job_id=job.id, candidate_id=cand.id, questions=items, model=model
    )
    row = db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_interview_qsets_candidate",
            set_={"questions": items, "model": model, "created_at": datetime.now(VN)},
        ).returning(InterviewQuestionSet.id)
    ).scalar_one()
    db.flush()
    qs = db.get(InterviewQuestionSet, row)
    assert qs is not None
    db.refresh(qs)
    return qs


def get_questions(
    db: Session, company_id: uuid.UUID, candidate_id: uuid.UUID
) -> InterviewQuestionSet | None:
    return db.scalar(
        select(InterviewQuestionSet).where(
            InterviewQuestionSet.company_id == company_id,
            InterviewQuestionSet.candidate_id == candidate_id,
        )
    )


# ---------- templates ----------


def get_template(db: Session, company_id: uuid.UUID, kind: str) -> tuple[str, str]:
    if kind not in KINDS:
        raise DomainError("Loại mẫu không hợp lệ.", code="bad_template_kind")
    row = db.scalar(
        select(InterviewTemplate).where(
            InterviewTemplate.company_id == company_id, InterviewTemplate.kind == kind
        )
    )
    return (row.subject, row.body) if row else DEFAULT_TEMPLATES[kind]


def save_template(
    db: Session, company_id: uuid.UUID, kind: str, subject: str, body: str
) -> tuple[str, str]:
    if kind not in KINDS:
        raise DomainError("Loại mẫu không hợp lệ.", code="bad_template_kind")
    db.execute(
        insert(InterviewTemplate)
        .values(company_id=company_id, kind=kind, subject=subject, body=body)
        .on_conflict_do_update(
            constraint="uq_interview_templates_kind", set_={"subject": subject, "body": body}
        )
    )
    return subject, body


def render(text: str, values: dict[str, str]) -> str:
    """Replace {placeholders}. Unknown placeholders are left as-is."""
    for key, val in values.items():
        text = text.replace("{" + key + "}", val)
    return text


def fmt_dt(dt: datetime) -> str:
    return dt.astimezone(VN).strftime("%H:%M %d/%m/%Y")


def _company_name(db: Session, company_id: uuid.UUID) -> str:
    c = db.get(Company, company_id)
    return c.name if c else ""


# ---------- schedules ----------


def create_schedule(
    db: Session,
    company_id: uuid.UUID,
    *,
    candidate_id: uuid.UUID,
    scheduled_at: datetime,
    location: str,
    interviewer_id: uuid.UUID | None,
) -> InterviewSchedule:
    cand = get_candidate(db, company_id, candidate_id)
    if interviewer_id:
        get_employee(db, company_id, interviewer_id)
    s = InterviewSchedule(
        company_id=company_id,
        job_id=cand.job_id,
        candidate_id=cand.id,
        scheduled_at=scheduled_at,
        location=location,
        interviewer_id=interviewer_id,
    )
    db.add(s)
    db.flush()
    return s


def get_schedule(db: Session, company_id: uuid.UUID, schedule_id: uuid.UUID) -> InterviewSchedule:
    s = db.scalar(
        select(InterviewSchedule).where(
            InterviewSchedule.id == schedule_id, InterviewSchedule.company_id == company_id
        )
    )
    if s is None:
        raise NotFound("Không tìm thấy lịch phỏng vấn.")
    return s


def list_schedules(
    db: Session, company_id: uuid.UUID, job_id: uuid.UUID | None
) -> list[InterviewSchedule]:
    stmt = select(InterviewSchedule).where(InterviewSchedule.company_id == company_id)
    if job_id:
        stmt = stmt.where(InterviewSchedule.job_id == job_id)
    return list(db.scalars(stmt.order_by(InterviewSchedule.scheduled_at).limit(200)))


def send_invite(
    db: Session, company_id: uuid.UUID, schedule: InterviewSchedule, channels: list[str]
) -> list[str]:
    """Render the invite for each channel and queue it. Returns the channels actually queued."""
    cand = get_candidate(db, company_id, schedule.candidate_id)
    job = get_job(db, company_id, schedule.job_id)
    values = {
        "ten_ung_vien": candidate_name(cand),
        "vi_tri": job.title,
        "thoi_gian": fmt_dt(schedule.scheduled_at),
        "dia_diem": schedule.location,
        "cong_ty": _company_name(db, company_id),
    }
    queued: list[str] = []
    for ch in channels:
        recipient = (decrypt(cand.email_enc) if ch == "email" else decrypt(cand.phone_enc)) or ""
        if not recipient:
            continue
        subject, body = get_template(db, company_id, f"invite_{ch}")
        ok = notify(
            db,
            company_id,
            channel=ch,
            recipient=recipient,
            subject=render(subject, values),
            body=render(body, values),
            dedupe_key=f"interview-invite:{schedule.id}:{ch}:{schedule.scheduled_at.isoformat()}",
        )
        if ok:
            queued.append(ch)
    if not queued:
        raise DomainError(
            "Không gửi được: ứng viên chưa có email/số điện thoại hoặc lời mời đã được gửi rồi.",
            code="nothing_to_send",
        )
    schedule.invite_sent_at = datetime.now(VN)
    return queued


# ---------- offers ----------


def create_offer(
    db: Session,
    company_id: uuid.UUID,
    *,
    candidate_id: uuid.UUID,
    position: str | None,
    salary: str,
    start_date: date | None,
    location: str,
) -> InterviewOffer:
    cand = get_candidate(db, company_id, candidate_id)
    job = get_job(db, company_id, cand.job_id)
    o = InterviewOffer(
        company_id=company_id,
        job_id=job.id,
        candidate_id=cand.id,
        position=position or job.title,
        salary=salary,
        start_date=start_date,
        location=location,
    )
    db.add(o)
    db.flush()
    return o


def get_offer(db: Session, company_id: uuid.UUID, offer_id: uuid.UUID) -> InterviewOffer:
    o = db.scalar(
        select(InterviewOffer).where(
            InterviewOffer.id == offer_id, InterviewOffer.company_id == company_id
        )
    )
    if o is None:
        raise NotFound("Không tìm thấy thư mời nhận việc.")
    return o


def list_offers(
    db: Session, company_id: uuid.UUID, job_id: uuid.UUID | None
) -> list[InterviewOffer]:
    stmt = select(InterviewOffer).where(InterviewOffer.company_id == company_id)
    if job_id:
        stmt = stmt.where(InterviewOffer.job_id == job_id)
    return list(db.scalars(stmt.order_by(InterviewOffer.created_at.desc()).limit(200)))


def render_offer(db: Session, company_id: uuid.UUID, offer: InterviewOffer) -> tuple[str, str]:
    cand = get_candidate(db, company_id, offer.candidate_id)
    values = {
        "ten_ung_vien": candidate_name(cand),
        "vi_tri": offer.position,
        "thoi_gian": offer.start_date.strftime("%d/%m/%Y") if offer.start_date else "sẽ thống nhất",
        "dia_diem": offer.location or "theo thỏa thuận",
        "cong_ty": _company_name(db, company_id),
        "muc_luong": offer.salary or "theo thỏa thuận",
    }
    subject, body = get_template(db, company_id, "offer_letter")
    return render(subject, values), render(body, values)


def offer_docx(db: Session, company_id: uuid.UUID, offer: InterviewOffer) -> bytes:
    subject, body = render_offer(db, company_id, offer)
    d = docx.Document()
    d.add_heading(subject or "Thư mời nhận việc", level=1)
    for para in body.split("\n"):
        d.add_paragraph(para)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def send_offer(db: Session, company_id: uuid.UUID, offer: InterviewOffer) -> None:
    cand = get_candidate(db, company_id, offer.candidate_id)
    email = decrypt(cand.email_enc)
    if not email:
        raise DomainError("Ứng viên chưa có email để gửi thư.", code="no_email")
    subject, body = render_offer(db, company_id, offer)
    notify(
        db,
        company_id,
        channel="email",
        recipient=email,
        subject=subject,
        body=body,
        dedupe_key=f"interview-offer:{offer.id}",
    )
    offer.sent_at = datetime.now(VN)


def interviewer_name(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID | None
) -> str | None:
    if employee_id is None:
        return None
    e = db.scalar(
        select(Employee).where(Employee.id == employee_id, Employee.company_id == company_id)
    )
    return e.full_name if e else None
