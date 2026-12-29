import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field

from app.api.deps import DbDep, HrDep, LimitDep, OffsetDep, UserDep

from . import service
from .models import PolicyDocument, PolicyQuestion

router = APIRouter(prefix="/api/policy", tags=["policy"])


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    filename: str
    status: str
    error: str | None
    pages: int
    chunk_count: int
    created_at: datetime


def doc_out(d: PolicyDocument) -> DocumentOut:
    return DocumentOut(
        id=d.id,
        title=d.title,
        filename=d.filename,
        status=d.status,
        error=service.error_message(d.error),
        pages=d.pages,
        chunk_count=d.chunk_count,
        created_at=d.created_at,
    )


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class AnswerOut(BaseModel):
    id: uuid.UUID
    question: str
    answer: str
    answered: bool
    sources: list[dict[str, Any]]


def answer_out(q: PolicyQuestion) -> AnswerOut:
    return AnswerOut(
        id=q.id, question=q.question, answer=q.answer, answered=q.answered, sources=q.sources
    )


class QuestionOut(AnswerOut):
    employee_id: uuid.UUID | None
    created_at: datetime


class FaqOut(BaseModel):
    question: str
    count: int
    answered: bool


class StatusOut(BaseModel):
    ready_documents: int


@router.get("/status")
def status(db: DbDep, user: UserDep) -> StatusOut:
    return StatusOut(ready_documents=service.ready_count(db, user.company_id))


@router.post("/ask")
def ask(body: AskIn, db: DbDep, user: UserDep) -> AnswerOut:
    row = service.ask(db, user, body.question)
    db.commit()
    return answer_out(row)


@router.get("/documents")
def list_documents(db: DbDep, user: HrDep) -> list[DocumentOut]:
    return [doc_out(d) for d in service.list_documents(db, user.company_id)]


@router.post("/documents", status_code=202, max_body_size=service.MAX_FILE_BYTES + 1024 * 1024)
def upload_document(
    db: DbDep,
    user: HrDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(max_length=200)] = "",
) -> DocumentOut:
    d = service.upload(db, user.company_id, file.file, file.filename or "noi-quy", title)
    db.commit()
    return doc_out(d)


@router.get("/documents/{doc_id}")
def get_document(doc_id: uuid.UUID, db: DbDep, user: HrDep) -> DocumentOut:
    return doc_out(service.get_document(db, user.company_id, doc_id))


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    service.delete_document(db, service.get_document(db, user.company_id, doc_id))
    db.commit()


@router.get("/questions")
def questions(
    db: DbDep, user: HrDep, limit: LimitDep = 50, offset: OffsetDep = 0
) -> list[QuestionOut]:
    return [
        QuestionOut(
            **answer_out(q).model_dump(), employee_id=q.employee_id, created_at=q.created_at
        )
        for q in service.recent_questions(db, user.company_id, limit, offset)
    ]


@router.get("/faq")
def faq(db: DbDep, user: HrDep) -> list[FaqOut]:
    return [FaqOut(question=q, count=n, answered=a) for q, n, a in service.faq(db, user.company_id)]
