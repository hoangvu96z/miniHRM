import uuid

from sqlalchemy.orm import Session

from app.features.notifications.service import notify
from app.modules.scheduler import today_vn
from app.registry import daily

from . import service

REMIND_DAYS = (15, 7)


@daily("contracts_reminders")
def contracts_reminders(db: Session, company_id: uuid.UUID) -> None:
    """Tell HR about contracts/probations ending within 15 and 7 days, and today's birthdays.

    Each message has a dedupe key, so it is sent once even if the job runs again.
    """
    today = today_vn()
    users = service.hr_users(db, company_id)
    ending, _ = service.upcoming(db, company_id, today, max(REMIND_DAYS))
    for c, name, left in ending:
        # Oldest milestone that applies: 15 days out, then 7 days out.
        milestone = 7 if left <= 7 else 15
        what = "thử việc" if c.type == "probation" else "hợp đồng lao động"
        subject = f"{what.capitalize()} của {name} sắp hết hạn"
        body = (
            f"{what.capitalize()} của {name} hết hạn ngày {c.end_date:%d/%m/%Y} (còn {left} ngày)."
        )
        for u in users:
            key = f"contract:{c.id}:{milestone}:{u.id}"
            notify(
                db,
                company_id,
                channel="email",
                recipient=u.email,
                subject=subject,
                body=body,
                dedupe_key=key + ":email",
            )
            if u.employee_id:
                notify(
                    db,
                    company_id,
                    channel="inapp",
                    employee_id=u.employee_id,
                    subject=subject,
                    body=body,
                    dedupe_key=key + ":inapp",
                )
    for e, day in service.upcoming(db, company_id, today, 0)[1]:
        if day != today:
            continue
        subject = f"Hôm nay là sinh nhật của {e.full_name}"
        for u in users:
            key = f"birthday:{e.id}:{today.year}:{u.id}"
            notify(
                db,
                company_id,
                channel="email",
                recipient=u.email,
                subject=subject,
                body=subject + ".",
                dedupe_key=key + ":email",
            )
            if u.employee_id:
                notify(
                    db,
                    company_id,
                    channel="inapp",
                    employee_id=u.employee_id,
                    subject=subject,
                    body=subject + ".",
                    dedupe_key=key + ":inapp",
                )
    db.commit()
