import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from app.api.deps import DbDep, HrDep, LimitDep, OffsetDep
from app.errors import NotFound
from app.modules.scheduler import today_vn

from . import service
from .models import Contract

router = APIRouter(prefix="/api/contracts", tags=["contracts"])

ContractType = Literal["probation", "fixed", "indefinite"]


class ContractIn(BaseModel):
    employee_id: uuid.UUID
    type: ContractType
    start_date: date
    end_date: date | None = None
    salary: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    note: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def _dates(self) -> "ContractIn":
        service.validate(self.type, self.start_date, self.end_date)
        return self


class ContractOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    type: str
    start_date: date
    end_date: date | None
    salary: int | None
    note: str
    file_name: str | None
    days_left: int | None


class ContractList(BaseModel):
    items: list[ContractOut]
    total: int


def out(c: Contract, name: str) -> ContractOut:
    left = (c.end_date - today_vn()).days if c.end_date else None
    return ContractOut(
        id=c.id,
        employee_id=c.employee_id,
        employee_name=name,
        type=c.type,
        start_date=c.start_date,
        end_date=c.end_date,
        salary=int(c.salary) if c.salary is not None else None,
        note=c.note,
        file_name=c.file_name,
        days_left=left,
    )


class UpcomingItem(BaseModel):
    kind: Literal["contract", "probation", "birthday"]
    employee_id: uuid.UUID
    employee_name: str
    date: date
    days_left: int
    contract_id: uuid.UUID | None = None


@router.get("")
def list_(
    db: DbDep,
    user: HrDep,
    employee_id: uuid.UUID | None = None,
    limit: LimitDep = 100,
    offset: OffsetDep = 0,
) -> ContractList:
    rows, total = service.list_contracts(
        db, user.company_id, employee_id=employee_id, limit=limit, offset=offset
    )
    return ContractList(items=[out(c, n) for c, n in rows], total=total)


@router.get("/upcoming")
def upcoming(
    db: DbDep, user: HrDep, days: Annotated[int, Query(ge=1, le=365)] = 30
) -> list[UpcomingItem]:
    today = today_vn()
    ending, birthdays = service.upcoming(db, user.company_id, today, days)
    items = [
        UpcomingItem(
            kind="probation" if c.type == "probation" else "contract",
            employee_id=c.employee_id,
            employee_name=name,
            date=c.end_date,
            days_left=left,
            contract_id=c.id,
        )
        for c, name, left in ending
    ]
    items += [
        UpcomingItem(
            kind="birthday",
            employee_id=e.id,
            employee_name=e.full_name,
            date=d,
            days_left=(d - today).days,
        )
        for e, d in birthdays
    ]
    return sorted(items, key=lambda i: i.days_left)


@router.post("", status_code=201)
def create(body: ContractIn, db: DbDep, user: HrDep) -> ContractOut:
    c = service.save(db, user.company_id, body.model_dump())
    db.commit()
    return out(c, service.employee_name(db, user.company_id, c.employee_id))


@router.put("/{contract_id}")
def update(contract_id: uuid.UUID, body: ContractIn, db: DbDep, user: HrDep) -> ContractOut:
    c = service.get_contract(db, user.company_id, contract_id)
    service.save(db, user.company_id, body.model_dump(), c)
    db.commit()
    return out(c, service.employee_name(db, user.company_id, c.employee_id))


@router.delete("/{contract_id}", status_code=204)
def delete(contract_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    service.delete_contract(db, service.get_contract(db, user.company_id, contract_id))
    db.commit()


@router.post("/{contract_id}/file", max_body_size=service.MAX_FILE_BYTES + 1024 * 1024)
def upload_file(
    contract_id: uuid.UUID, db: DbDep, user: HrDep, file: Annotated[UploadFile, File()]
) -> ContractOut:
    c = service.get_contract(db, user.company_id, contract_id)
    service.attach_file(db, user.company_id, c, file.file, file.filename or "hop-dong.pdf")
    db.commit()
    return out(c, service.employee_name(db, user.company_id, c.employee_id))


@router.get("/{contract_id}/file")
def download_file(contract_id: uuid.UUID, db: DbDep, user: HrDep) -> FileResponse:
    c = service.get_contract(db, user.company_id, contract_id)
    if not c.file_path:
        raise NotFound("Hợp đồng chưa có file đính kèm.")
    return FileResponse(c.file_path, media_type="application/pdf", filename=c.file_name)
