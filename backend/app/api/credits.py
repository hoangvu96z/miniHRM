from fastapi import APIRouter

from app.api.deps import DbDep, LimitDep, OffsetDep, UserDep
from app.api.schemas import CreditsOut, LedgerItem
from app.modules import credits

router = APIRouter(prefix="/api/credits", tags=["credits"])


@router.get("")
def get_credits(
    db: DbDep, user: UserDep, limit: LimitDep = 50, offset: OffsetDep = 0
) -> CreditsOut:
    rows = credits.history(db, user.company_id, limit, offset)
    return CreditsOut(
        balance=credits.balance(db, user.company_id),
        available=credits.available_for_new(db, user.company_id),
        items=[
            LedgerItem(
                id=r.id, delta=r.delta, reason=r.reason, note=r.note, created_at=r.created_at
            )
            for r in rows
        ],
    )
