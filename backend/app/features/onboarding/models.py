import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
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


class OnboardingTemplate(Base):
    __tablename__ = "onboarding_templates"

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    # [{day: 1..7, title, description, owner: "employee" | "manager"}]
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_at: Mapped[datetime] = _created()


class OnboardingPlan(Base):
    __tablename__ = "onboarding_plans"

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_onboarding_plans_employee"),
        nullable=False,
        index=True,
    )
    template_name: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = _created()


class OnboardingItem(Base):
    __tablename__ = "onboarding_items"

    id: Mapped[uuid.UUID] = _pk()
    company_id: Mapped[uuid.UUID] = _company()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("onboarding_plans.id", ondelete="CASCADE", name="fk_onboarding_items_plan"),
        nullable=False,
        index=True,
    )
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    owner: Mapped[str] = mapped_column(String(20), nullable=False)  # employee | manager
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signed_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signed_off_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL", name="fk_onboarding_items_signed_off_by"),
    )
