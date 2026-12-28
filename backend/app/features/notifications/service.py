"""Notification outbox.

Features send messages through notify(); never call SMTP or Zalo directly.
"""

import logging
import smtplib
import uuid
from datetime import UTC, datetime
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Notification
from app.modules import tasks
from app.security import decrypt

log = logging.getLogger(__name__)
CHANNELS = ("email", "zalo", "inapp")


def notify(
    db: Session,
    company_id: uuid.UUID,
    *,
    channel: str,
    body: str,
    subject: str = "",
    recipient: str = "",
    employee_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
    send_after: datetime | None = None,
) -> bool:
    """Queue a message. Returns False if a message with the same dedupe_key already exists."""
    if channel not in CHANNELS:
        raise ValueError(channel)
    values: dict[str, object] = {
        "company_id": company_id,
        "employee_id": employee_id,
        "channel": channel,
        "recipient": recipient,
        "subject": subject[:300],
        "body": body,
        "dedupe_key": dedupe_key,
    }
    if send_after:
        values["send_after"] = send_after
    stmt = insert(Notification).values(**values)
    if dedupe_key:
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["company_id", "dedupe_key"],
            index_where=Notification.dedupe_key.isnot(None),
        )
    row = db.execute(stmt.returning(Notification.id)).scalar_one_or_none()
    if row is not None and channel != "inapp":
        tasks.enqueue(db, company_id, "send_notification", {"id": str(row)})
    return row is not None


def _send_email(n: Notification) -> str:
    s = get_settings()
    if not s.smtp_host or not n.recipient:
        return "skipped"
    msg = EmailMessage()
    msg["From"] = s.smtp_from
    msg["To"] = n.recipient
    msg["Subject"] = n.subject or "Thông báo từ miniHRM"
    msg.set_content(n.body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as smtp:
        smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password.get_secret_value())
        smtp.send_message(msg)
    return "sent"


def _send_zalo(n: Notification) -> str:
    """Zalo ZNS template message by phone. Needs an approved template with a `content` param."""
    s = get_settings()
    token = s.zalo_access_token.get_secret_value()
    if not token or not s.zalo_template_id or not n.recipient:
        return "skipped"
    phone = n.recipient
    if phone.startswith("0"):
        phone = "84" + phone[1:]
    resp = httpx.post(
        "https://business.openapi.zalo.me/message/template",
        headers={"access_token": token},
        json={
            "phone": phone,
            "template_id": s.zalo_template_id,
            "template_data": {"content": n.body[:400]},
            "tracking_id": str(n.id),
        },
        timeout=30,
    )
    data = resp.json() if resp.content else {}
    if resp.status_code != 200 or data.get("error", 0) != 0:
        raise RuntimeError(f"zalo error {resp.status_code} {data.get('error')}")
    return "sent"


def deliver(db: Session, company_id: uuid.UUID, notification_id: uuid.UUID) -> None:
    n = db.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.company_id == company_id
        )
    )
    if n is None or n.status != "pending":
        return
    if n.channel == "zalo" and not n.recipient and n.employee_id:
        from app.models import Employee

        emp = db.get(Employee, n.employee_id)
        n.recipient = (decrypt(emp.phone_enc) or "") if emp and emp.company_id == company_id else ""
    try:
        n.status = _send_email(n) if n.channel == "email" else _send_zalo(n)
        n.sent_at = datetime.now(UTC) if n.status == "sent" else None
    except Exception as exc:
        n.status = "failed"
        n.error = type(exc).__name__ + ": " + str(exc)[:200]
        log.warning(
            "notification failed id=%s channel=%s err=%s", n.id, n.channel, type(exc).__name__
        )
    db.commit()


def inbox(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, limit: int = 50
) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(
                Notification.company_id == company_id,
                Notification.employee_id == employee_id,
                Notification.channel == "inapp",
            )
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
    )
