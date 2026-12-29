import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class IdCardRecord(Base):
    """OCR result of a citizen ID card. Personal fields are encrypted (app.security.encrypt)."""

    __tablename__ = "idcard_records"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE", name="fk_idcard_records_company_id"),
        nullable=False,
        index=True,
    )
    employee_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL", name="fk_idcard_records_employee_id"),
        index=True,
    )
    # processing | review | saved | failed
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="processing")
    error: Mapped[str | None] = mapped_column(String(100))
    front_path: Mapped[str | None] = mapped_column(String(500))
    back_path: Mapped[str | None] = mapped_column(String(500))
    id_number_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    full_name_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    birth_date_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    hometown_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    address_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    issue_date_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    sex: Mapped[str | None] = mapped_column(String(10))
    nationality: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
