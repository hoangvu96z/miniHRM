"""Training documents -> multiple-choice quiz, assignment and auto-grading."""

import shutil
import uuid
from pathlib import Path
from typing import IO, Any

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.client import CallContext, complete_json
from app.config import get_settings
from app.errors import DomainError, NotFound, PipelineError
from app.features.employees.service import get_employee
from app.features.training.models import (
    TrainingAssignment,
    TrainingAttempt,
    TrainingCourse,
    TrainingQuestion,
)
from app.modules import extract, ingest
from app.modules.redact import redact

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_SOURCE_CHARS = 12_000
QUESTION_COUNT = 10
ALLOWED_MIME = {ingest.PDF, ingest.DOCX}


class GeneratedQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    source_quote: str = Field(default="", max_length=600)


class GeneratedQuiz(BaseModel):
    questions: list[GeneratedQuestion] = Field(min_length=1, max_length=20)


QUIZ_SYSTEM = (
    f"You write a quiz from a company training document. Return JSON "
    f'{{"questions": [{{"question", "options", "correct_index", "source_quote"}}]}} with exactly '
    f"{QUESTION_COUNT} multiple-choice questions. Each has 4 options and exactly one correct "
    "option; 'correct_index' is its zero-based index. 'source_quote' is a short sentence copied "
    "verbatim from the document that proves the answer. Only ask about facts stated in the "
    "document. Write in the document's language (Vietnamese by default). Return JSON only."
)


def get_course(db: Session, company_id: uuid.UUID, course_id: uuid.UUID) -> TrainingCourse:
    c = db.scalar(
        select(TrainingCourse).where(
            TrainingCourse.id == course_id, TrainingCourse.company_id == company_id
        )
    )
    if c is None:
        raise NotFound("Không tìm thấy bài đào tạo.")
    return c


def questions_of(db: Session, course: TrainingCourse) -> list[TrainingQuestion]:
    return list(
        db.scalars(
            select(TrainingQuestion)
            .where(
                TrainingQuestion.course_id == course.id,
                TrainingQuestion.company_id == course.company_id,
            )
            .order_by(TrainingQuestion.position)
        )
    )


def validate_question(options: list[str], correct_index: int) -> None:
    if not 2 <= len(options) <= 6 or any(not o.strip() for o in options):
        raise DomainError("Mỗi câu hỏi cần từ 2 đến 6 đáp án, không để trống.", code="bad_options")
    if not 0 <= correct_index < len(options):
        raise DomainError("Đáp án đúng không nằm trong danh sách lựa chọn.", code="bad_answer")


def create_course(
    db: Session, company_id: uuid.UUID, title: str, filename: str, stream: IO[bytes]
) -> TrainingCourse:
    stored = ingest.save_stream(stream, MAX_FILE_BYTES)
    if stored.mime not in ALLOWED_MIME:
        stored.path.unlink(missing_ok=True)
        raise DomainError("Chỉ nhận file PDF hoặc DOCX.", code="unsupported_type")
    folder = get_settings().data_dir / "training" / str(company_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / stored.sha256
    if target.exists():
        stored.path.unlink(missing_ok=True)
    else:
        shutil.move(stored.path, target)
    course = TrainingCourse(
        company_id=company_id,
        title=title,
        filename=filename[:300],
        file_path=str(target),
        mime=stored.mime or "",
    )
    db.add(course)
    db.flush()
    return course


def generate_questions(db: Session, company_id: uuid.UUID, course_id: uuid.UUID) -> None:
    """Task body: read the file, ask the LLM for a quiz, store it as a draft."""
    course = get_course(db, company_id, course_id)
    ctx = CallContext(db=db, company_id=company_id, ref_id=course.id, purpose="training_quiz")
    try:
        extracted = extract.extract(ctx, Path(course.file_path), course.filename, course.mime)
        text = redact(extracted.text).text[:MAX_SOURCE_CHARS]
        if len(text.strip()) < 200:
            raise DomainError("Tài liệu quá ngắn để tạo câu hỏi.", code="too_short")
        quiz, _model = complete_json(ctx, QUIZ_SYSTEM, f"Document:\n{text}", GeneratedQuiz)
    except DomainError as exc:
        course.status, course.error = "failed", exc.message
        return
    except PipelineError:  # reason only, never the document content
        course.status, course.error = "failed", "Không tạo được câu hỏi từ tài liệu này."
        return
    valid = [
        q for q in quiz.questions if len(q.options) >= 2 and 0 <= q.correct_index < len(q.options)
    ][:QUESTION_COUNT]
    if not valid:
        course.status, course.error = "failed", "AI trả kết quả không hợp lệ."
        return
    for old in questions_of(db, course):
        db.delete(old)
    db.flush()
    for i, q in enumerate(valid):
        db.add(
            TrainingQuestion(
                company_id=company_id,
                course_id=course.id,
                position=i,
                question=q.question,
                options=q.options,
                correct_index=q.correct_index,
                source_quote=q.source_quote,
            )
        )
    course.status, course.error = "draft", None


def replace_questions(
    db: Session, course: TrainingCourse, items: list[dict[str, Any]]
) -> list[TrainingQuestion]:
    if course.status == "generating":
        raise DomainError("Bài đang được tạo câu hỏi, vui lòng chờ.", code="generating")
    for it in items:
        validate_question(it["options"], it["correct_index"])
    for old in questions_of(db, course):
        db.delete(old)
    db.flush()
    rows = [
        TrainingQuestion(
            company_id=course.company_id,
            course_id=course.id,
            position=i,
            question=it["question"],
            options=it["options"],
            correct_index=it["correct_index"],
            source_quote=it.get("source_quote", ""),
        )
        for i, it in enumerate(items)
    ]
    db.add_all(rows)
    if course.status == "failed":
        course.status, course.error = "draft", None
    db.flush()
    return rows


def publish(db: Session, course: TrainingCourse) -> None:
    if course.status not in ("draft", "published"):
        raise DomainError("Bài chưa có câu hỏi để xuất bản.", code="not_ready")
    if not questions_of(db, course):
        raise DomainError("Cần ít nhất một câu hỏi trước khi xuất bản.", code="no_questions")
    course.status = "published"


def assign(db: Session, course: TrainingCourse, employee_ids: list[uuid.UUID]) -> int:
    if course.status != "published":
        raise DomainError("Hãy xuất bản bài trước khi giao.", code="not_published")
    added = 0
    for eid in dict.fromkeys(employee_ids):
        get_employee(db, course.company_id, eid)
        exists = db.scalar(
            select(TrainingAssignment.id).where(
                TrainingAssignment.course_id == course.id, TrainingAssignment.employee_id == eid
            )
        )
        if exists:
            continue
        db.add(
            TrainingAssignment(company_id=course.company_id, course_id=course.id, employee_id=eid)
        )
        added += 1
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DomainError("Có nhân viên đã được giao bài này.") from None
    return added


def assigned_course(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID | None, course_id: uuid.UUID
) -> TrainingCourse:
    """Course visible to this employee: published and assigned. Otherwise 404."""
    if employee_id is None:
        raise NotFound("Không tìm thấy bài đào tạo.")
    course = get_course(db, company_id, course_id)
    ok = db.scalar(
        select(TrainingAssignment.id).where(
            TrainingAssignment.course_id == course_id,
            TrainingAssignment.employee_id == employee_id,
            TrainingAssignment.company_id == company_id,
        )
    )
    if course.status != "published" or ok is None:
        raise NotFound("Không tìm thấy bài đào tạo.")
    return course


def grade(
    db: Session, course: TrainingCourse, employee_id: uuid.UUID, answers: list[int]
) -> tuple[TrainingAttempt, list[dict[str, Any]]]:
    qs = questions_of(db, course)
    if len(answers) != len(qs):
        raise DomainError("Cần trả lời đủ tất cả các câu hỏi.", code="incomplete")
    detail: list[dict[str, Any]] = []
    score = 0
    for q, a in zip(qs, answers, strict=True):
        if not -1 <= a < len(q.options):
            raise DomainError("Đáp án được chọn không hợp lệ.", code="bad_answer")
        ok = a == q.correct_index
        score += ok
        detail.append(
            {
                "question_id": q.id,
                "chosen": a,
                "correct_index": q.correct_index,
                "is_correct": ok,
                "source_quote": q.source_quote,
            }
        )
    attempt = TrainingAttempt(
        company_id=course.company_id,
        course_id=course.id,
        employee_id=employee_id,
        answers=answers,
        score=score,
        total=len(qs),
    )
    db.add(attempt)
    db.flush()
    return attempt, detail


def best_scores(
    db: Session, company_id: uuid.UUID, course_id: uuid.UUID
) -> dict[uuid.UUID, tuple[int, int, int]]:
    """employee_id -> (best score, total, attempts)."""
    rows = db.execute(
        select(
            TrainingAttempt.employee_id,
            func.max(TrainingAttempt.score),
            func.max(TrainingAttempt.total),
            func.count(),
        )
        .where(TrainingAttempt.company_id == company_id, TrainingAttempt.course_id == course_id)
        .group_by(TrainingAttempt.employee_id)
    ).all()
    return {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in rows}
