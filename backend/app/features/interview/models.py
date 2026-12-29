import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )


def _company() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class InterviewQuestionSet(Base):
    """AI-generated questions for one candidate (replaced on regenerate)."""

    __tablename__ = "interview_question_sets"
    __table_args__ = (
        UniqueConstraint("company_id", "candidate_id", name="uq_interview_qsets_candidate"),
    )

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE", name="fk_interview_qsets_job"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE", name="fk_interview_qsets_candidate"),
        nullable=False,
    )
    questions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    model: Mapped[str] = mapped_column(String(100), nullable=False, server_default="")
    created_at: Mapped[datetime] = _created()


class InterviewSchedule(Base):
    __tablename__ = "interview_schedules"

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE", name="fk_interview_schedules_job"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE", name="fk_interview_schedules_candidate"),
        nullable=False,
    )
    interviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL", name="fk_interview_schedules_interviewer"),
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str] = mapped_column(String(500), nullable=False, server_default="")
    # scheduled | done | cancelled
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="scheduled")
    invite_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class InterviewTemplate(Base):
    """Company override of a message template. Defaults live in code."""

    __tablename__ = "interview_templates"
    __table_args__ = (UniqueConstraint("company_id", "kind", name="uq_interview_templates_kind"),)

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    kind: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # invite_email | invite_zalo | offer_letter
    subject: Mapped[str] = mapped_column(String(300), nullable=False, server_default="")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created()


class InterviewOffer(Base):
    __tablename__ = "interview_offers"

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE", name="fk_interview_offers_job"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE", name="fk_interview_offers_candidate"),
        nullable=False,
    )
    position: Mapped[str] = mapped_column(String(300), nullable=False)
    salary: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    start_date: Mapped[date | None] = mapped_column(Date)
    location: Mapped[str] = mapped_column(String(500), nullable=False, server_default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
