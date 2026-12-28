"""HTTP request/response models."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field

from app.ai.schemas import Criterion, HardFilters

CandidateStatus = Literal["new", "shortlisted", "rejected"]


class RegisterIn(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    full_name: str = Field(default="", max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class MeOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    company_id: uuid.UUID
    company_name: str
    role: str
    employee_id: uuid.UUID | None
    credit_balance: int
    credits_available: int


class JobIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    jd_text: str = Field(default="", max_length=20_000)


class JobPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    jd_text: str | None = Field(default=None, max_length=20_000)
    status: Literal["open", "closed"] | None = None


class CriteriaIn(BaseModel):
    criteria: list[Criterion] = Field(min_length=1, max_length=20)
    hard_filters: HardFilters = Field(default_factory=HardFilters)


class JobOut(BaseModel):
    id: uuid.UUID
    title: str
    jd_text: str
    criteria: list[Criterion]
    hard_filters: HardFilters
    criteria_version: int
    criteria_status: str
    status: str
    created_at: datetime


class JobListItem(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    created_at: datetime
    cv_total: int
    cv_done: int
    cv_pending: int
    cv_failed: int
    passed: int


class UploadOut(BaseModel):
    accepted: int
    zips: int
    duplicates: list[str]
    rejected: list[dict[str, str]]


class FailureOut(BaseModel):
    cv_file_id: uuid.UUID
    name: str
    code: str
    message: str


class ProgressOut(BaseModel):
    total: int
    queued: int
    processing: int
    done: int
    failed: int
    no_credit: int
    unzipping: int
    failures: list[FailureOut]


class CountOut(BaseModel):
    count: int


class CandidateListItem(BaseModel):
    id: uuid.UUID
    name: str | None
    total: float | None
    passed_hard_filter: bool | None
    hard_filter_reasons: list[str]
    years_experience: float | None
    location: str
    headline: str
    top_skills: list[str]
    cv_language: str | None
    status: CandidateStatus
    is_duplicate: bool
    stale_score: bool
    file_name: str


class CandidateList(BaseModel):
    items: list[CandidateListItem]
    total: int


class CandidateDetail(CandidateListItem):
    job_id: uuid.UUID
    email: str | None
    phone: str | None
    profile: dict[str, Any]
    breakdown: list[dict[str, Any]]
    summary: str
    note: str
    file_mime: str
    extract_method: str | None
    duplicate_of_id: uuid.UUID | None
    model: str | None


class CandidatePatch(BaseModel):
    status: CandidateStatus | None = None
    note: str | None = Field(default=None, max_length=5000)


class BulkStatusIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    status: CandidateStatus


class LedgerItem(BaseModel):
    id: uuid.UUID
    delta: int
    reason: str
    note: str
    created_at: datetime


class CreditsOut(BaseModel):
    balance: int
    available: int
    items: list[LedgerItem]
