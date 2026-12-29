import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import _company_fk, _created, _uuid_pk


class PerformanceTemplate(Base):
    """A saved KPI set for an industry + job title."""

    __tablename__ = "performance_templates"

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    industry: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    # list of {name, weight, measure, target}
    kpis: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_at: Mapped[datetime] = _created()


class PerformanceCycle(Base):
    __tablename__ = "performance_cycles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    period_type: Mapped[str] = mapped_column(String(20), nullable=False)  # monthly | quarterly
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open")
    created_at: Mapped[datetime] = _created()


class PerformanceReview(Base):
    """One employee in one cycle: KPIs, self-assessment, manager input, AI summary."""

    __tablename__ = "performance_reviews"
    __table_args__ = (
        UniqueConstraint("cycle_id", "employee_id", name="uq_performance_reviews_cycle_employee"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    cycle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "performance_cycles.id", ondelete="CASCADE", name="fk_performance_reviews_cycle"
        ),
        nullable=False,
        index=True,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_performance_reviews_employee"),
        nullable=False,
        index=True,
    )
    # list of {name, weight, measure, target, self_score, manager_score}; scores 1-5
    kpis: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    self_bullets: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    manager_comment: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    self_score: Mapped[float | None] = mapped_column(Float)
    manager_score: Mapped[float | None] = mapped_column(Float)
    # {strengths: [...], improvements: [...], overall: str}
    ai_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # assigned | self_done | manager_done
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="assigned")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    created_at: Mapped[datetime] = _created()
