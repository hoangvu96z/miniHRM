from typing import Annotated

from fastapi import APIRouter, Cookie, Response

from app.api.deps import SESSION_COOKIE, DbDep, UserDep
from app.api.schemas import LoginIn, MeOut, RegisterIn
from app.config import get_settings
from app.models import User
from app.modules import accounts, credits

router = APIRouter(prefix="/api", tags=["auth"])


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=s.session_days * 86400,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )


def _me(db: DbDep, user: User) -> MeOut:
    company = accounts.get_company(db, user.company_id)
    return MeOut(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        company_id=company.id,
        company_name=company.name,
        role=user.role,
        employee_id=user.employee_id,
        credit_balance=company.credit_balance,
        credits_available=credits.available_for_new(db, company.id),
    )


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: DbDep, response: Response) -> MeOut:
    user = accounts.register(db, body.company_name, body.email, body.password, body.full_name)
    _set_cookie(response, accounts.create_session(db, user))
    return _me(db, user)


@router.post("/auth/login")
def login(body: LoginIn, db: DbDep, response: Response) -> MeOut:
    user = accounts.authenticate(db, body.email, body.password)
    _set_cookie(response, accounts.create_session(db, user))
    return _me(db, user)


@router.post("/auth/logout", status_code=204)
def logout(
    db: DbDep, response: Response, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None
) -> None:
    if token:
        accounts.end_session(db, token)
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me")
def me(db: DbDep, user: UserDep) -> MeOut:
    return _me(db, user)
