from typing import Annotated

from fastapi import Cookie, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import Unauthorized
from app.models import User
from app.modules import accounts

SESSION_COOKIE = "minihrm_session"

DbDep = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbDep, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None
) -> User:
    if not token:
        raise Unauthorized()
    user = accounts.user_for_token(db, token)
    if user is None:
        raise Unauthorized("Phiên đăng nhập đã hết hạn.", code="session_expired")
    return user


UserDep = Annotated[User, Depends(get_current_user)]
LimitDep = Annotated[int, Query(ge=1, le=200)]
OffsetDep = Annotated[int, Query(ge=0)]


ROLE_RANK = {"employee": 0, "manager": 1, "hr": 2, "owner": 3}


def require_role(minimum: str):  # type: ignore[no-untyped-def]
    """Dependency factory: `user: Annotated[User, Depends(require_role("hr"))]`."""
    from app.errors import Forbidden

    def dep(user: UserDep) -> User:
        if ROLE_RANK.get(user.role, -1) < ROLE_RANK[minimum]:
            raise Forbidden()
        return user

    return dep


HrDep = Annotated[User, Depends(require_role("hr"))]
ManagerDep = Annotated[User, Depends(require_role("manager"))]
