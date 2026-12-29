import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, PrimaryKeyConstraint, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import _company_fk, _created, _uuid_pk


class PulseSurvey(Base):
    __tablename__ = "analytics_surveys"

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    # list of {id, text, kind: scale|text}
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open")
    # {themes: [{theme, count, percent}], text_answers: int}
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()


class PulseResponse(Base):
    """Anonymous answer set. Deliberately has no user, employee or timestamp column."""

    __tablename__ = "analytics_survey_responses"

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    survey_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "analytics_surveys.id", ondelete="CASCADE", name="fk_analytics_responses_survey"
        ),
        nullable=False,
        index=True,
    )
    # list of {question_id, value, text}
    answers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)


class PulseParticipation(Base):
    """Who already voted. Not linked to the response row, no timestamp."""

    __tablename__ = "analytics_survey_participation"
    __table_args__ = (
        PrimaryKeyConstraint("survey_id", "employee_id", name="pk_analytics_participation"),
    )

    survey_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analytics_surveys.id", ondelete="CASCADE", name="fk_analytics_part_survey"),
        nullable=False,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_analytics_part_employee"),
        nullable=False,
    )
    company_id: Mapped[uuid.UUID] = _company_fk()
