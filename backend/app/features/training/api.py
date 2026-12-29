import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import DbDep, HrDep, UserDep
from app.features.training import service
from app.features.training.models import (
    TrainingAssignment,
    TrainingCourse,
    TrainingQuestion,
)
from app.models import Employee
from app.modules import tasks

router = APIRouter(prefix="/api/training", tags=["training"])


class CourseOut(BaseModel):
    id: uuid.UUID
    title: str
    filename: str
    status: str
    error: str | None
    created_at: datetime


class QuestionOut(BaseModel):
    id: uuid.UUID
    question: str
    options: list[str]
    correct_index: int
    source_quote: str


class CourseDetail(CourseOut):
    questions: list[QuestionOut]


def course_out(c: TrainingCourse) -> CourseOut:
    return CourseOut(
        id=c.id,
        title=c.title,
        filename=c.filename,
        status=c.status,
        error=c.error,
        created_at=c.created_at,
    )


def question_out(q: TrainingQuestion) -> QuestionOut:
    return QuestionOut(
        id=q.id,
        question=q.question,
        options=q.options,
        correct_index=q.correct_index,
        source_quote=q.source_quote,
    )


def detail(db: Session, c: TrainingCourse) -> CourseDetail:
    return CourseDetail(
        **course_out(c).model_dump(),
        questions=[question_out(q) for q in service.questions_of(db, c)],
    )


@router.post("/courses", status_code=201, max_body_size=service.MAX_FILE_BYTES + 1024 * 1024)
def create_course(
    db: DbDep,
    user: HrDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=1, max_length=200)],
) -> CourseOut:
    c = service.create_course(db, user.company_id, title, file.filename or "tai-lieu", file.file)
    tasks.enqueue(db, user.company_id, "training_generate", {"course_id": str(c.id)})
    db.commit()
    return course_out(c)


@router.get("/courses")
def list_courses(db: DbDep, user: HrDep) -> list[CourseOut]:
    rows = db.scalars(
        select(TrainingCourse)
        .where(TrainingCourse.company_id == user.company_id)
        .order_by(TrainingCourse.created_at.desc())
        .limit(200)
    )
    return [course_out(c) for c in rows]


@router.get("/courses/{course_id}")
def get_course(course_id: uuid.UUID, db: DbDep, user: HrDep) -> CourseDetail:
    return detail(db, service.get_course(db, user.company_id, course_id))


@router.post("/courses/{course_id}/regenerate")
def regenerate(course_id: uuid.UUID, db: DbDep, user: HrDep) -> CourseOut:
    c = service.get_course(db, user.company_id, course_id)
    c.status, c.error = "generating", None
    tasks.enqueue(db, user.company_id, "training_generate", {"course_id": str(c.id)})
    db.commit()
    return course_out(c)


class QuestionIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    source_quote: str = Field(default="", max_length=600)


class QuestionsIn(BaseModel):
    questions: list[QuestionIn] = Field(max_length=30)


@router.put("/courses/{course_id}/questions")
def edit_questions(course_id: uuid.UUID, body: QuestionsIn, db: DbDep, user: HrDep) -> CourseDetail:
    c = service.get_course(db, user.company_id, course_id)
    service.replace_questions(db, c, [q.model_dump() for q in body.questions])
    db.commit()
    return detail(db, c)


@router.post("/courses/{course_id}/publish")
def publish(course_id: uuid.UUID, db: DbDep, user: HrDep) -> CourseOut:
    c = service.get_course(db, user.company_id, course_id)
    service.publish(db, c)
    db.commit()
    return course_out(c)


class AssignIn(BaseModel):
    employee_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class AssignOut(BaseModel):
    assigned: int


@router.post("/courses/{course_id}/assign", status_code=201)
def assign(course_id: uuid.UUID, body: AssignIn, db: DbDep, user: HrDep) -> AssignOut:
    c = service.get_course(db, user.company_id, course_id)
    n = service.assign(db, c, body.employee_ids)
    db.commit()
    return AssignOut(assigned=n)


class ResultRow(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    best_score: int | None
    total: int | None
    attempts: int


@router.get("/courses/{course_id}/results")
def results(course_id: uuid.UUID, db: DbDep, user: HrDep) -> list[ResultRow]:
    c = service.get_course(db, user.company_id, course_id)
    best = service.best_scores(db, user.company_id, c.id)
    rows = db.execute(
        select(Employee)
        .join(TrainingAssignment, TrainingAssignment.employee_id == Employee.id)
        .where(
            TrainingAssignment.course_id == c.id, TrainingAssignment.company_id == user.company_id
        )
        .order_by(Employee.full_name)
    ).scalars()
    out: list[ResultRow] = []
    for e in rows:
        s = best.get(e.id)
        out.append(
            ResultRow(
                employee_id=e.id,
                employee_name=e.full_name,
                best_score=s[0] if s else None,
                total=s[1] if s else None,
                attempts=s[2] if s else 0,
            )
        )
    return out


# ------------------------------------------------------------ employee side
class MyCourse(BaseModel):
    course_id: uuid.UUID
    title: str
    best_score: int | None
    total: int | None
    attempts: int


@router.get("/my")
def my_courses(db: DbDep, user: UserDep) -> list[MyCourse]:
    if user.employee_id is None:
        return []
    rows = db.execute(
        select(TrainingCourse)
        .join(TrainingAssignment, TrainingAssignment.course_id == TrainingCourse.id)
        .where(
            TrainingAssignment.employee_id == user.employee_id,
            TrainingAssignment.company_id == user.company_id,
            TrainingCourse.company_id == user.company_id,
            TrainingCourse.status == "published",
        )
        .order_by(TrainingAssignment.created_at.desc())
    ).scalars()
    out: list[MyCourse] = []
    for c in rows:
        s = service.best_scores(db, user.company_id, c.id).get(user.employee_id)
        out.append(
            MyCourse(
                course_id=c.id,
                title=c.title,
                best_score=s[0] if s else None,
                total=s[1] if s else None,
                attempts=s[2] if s else 0,
            )
        )
    return out


class QuizQuestion(BaseModel):
    id: uuid.UUID
    question: str
    options: list[str]


class Quiz(BaseModel):
    course_id: uuid.UUID
    title: str
    questions: list[QuizQuestion]


@router.get("/my/{course_id}")
def my_quiz(course_id: uuid.UUID, db: DbDep, user: UserDep) -> Quiz:
    c = service.assigned_course(db, user.company_id, user.employee_id, course_id)
    return Quiz(
        course_id=c.id,
        title=c.title,
        questions=[
            QuizQuestion(id=q.id, question=q.question, options=q.options)
            for q in service.questions_of(db, c)
        ],
    )


class AttemptIn(BaseModel):
    answers: list[int] = Field(max_length=30)


class AnswerDetail(BaseModel):
    question_id: uuid.UUID
    chosen: int
    correct_index: int
    is_correct: bool
    source_quote: str


class AttemptOut(BaseModel):
    score: int
    total: int
    details: list[AnswerDetail]


@router.post("/my/{course_id}/attempt", status_code=201)
def attempt(course_id: uuid.UUID, body: AttemptIn, db: DbDep, user: UserDep) -> AttemptOut:
    c = service.assigned_course(db, user.company_id, user.employee_id, course_id)
    assert user.employee_id is not None
    a, det = service.grade(db, c, user.employee_id, body.answers)
    db.commit()
    return AttemptOut(score=a.score, total=a.total, details=[AnswerDetail(**d) for d in det])
