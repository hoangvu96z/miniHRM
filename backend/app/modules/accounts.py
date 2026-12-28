"""Registration, login and sessions."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import Conflict, Unauthorized
from app.models import Company, User, UserSession
from app.modules import credits
from app.security import (
    hash_password,
    hash_token,
    new_session_token,
    normalize_email,
    verify_password,
)

# Precomputed hash so failed logins for unknown emails take the same time.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def register(db: Session, company_name: str, email: str, password: str, full_name: str) -> User:
    company = Company(name=company_name.strip())
    db.add(company)
    db.flush()
    user = User(
        company_id=company.id,
        email=normalize_email(email),
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role="owner",
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("Email này đã được đăng ký.", code="email_taken") from exc
    bonus = get_settings().signup_bonus_credits
    if bonus:
        credits.grant(db, company.id, bonus, "signup_bonus", "Tặng khi đăng ký")
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        verify_password(_DUMMY_HASH, password)
        raise Unauthorized("Email hoặc mật khẩu không đúng.", code="bad_credentials")
    if not verify_password(user.password_hash, password):
        raise Unauthorized("Email hoặc mật khẩu không đúng.", code="bad_credentials")
    return user


def create_session(db: Session, user: User) -> str:
    token, token_hash = new_session_token()
    expires = datetime.now(UTC) + timedelta(days=get_settings().session_days)
    db.add(
        UserSession(
            company_id=user.company_id, user_id=user.id, token_hash=token_hash, expires_at=expires
        )
    )
    db.commit()
    return token


def user_for_token(db: Session, token: str) -> User | None:
    row = db.execute(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == hash_token(token), UserSession.expires_at > datetime.now(UTC)
        )
    ).scalar_one_or_none()
    return row


def end_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    db.commit()


def get_company(db: Session, company_id: uuid.UUID) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise Unauthorized()
    return company
