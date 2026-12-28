"""Pydantic schemas for LLM JSON output and for criteria/filters stored on jobs."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

DegreeLevel = Literal["none", "high_school", "college", "bachelor", "master", "phd"]
DEGREE_RANK: dict[str, int] = {
    "none": 0,
    "high_school": 1,
    "college": 2,
    "bachelor": 3,
    "master": 4,
    "phd": 5,
}


class Criterion(BaseModel):
    id: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    kind: Literal["must", "nice"] = "must"
    weight: int = Field(default=3, ge=1, le=5)


class HardFilters(BaseModel):
    min_years_experience: float | None = Field(default=None, ge=0, le=50)
    max_years_experience: float | None = Field(default=None, ge=0, le=60)
    locations: list[str] = Field(default_factory=list, max_length=20)
    min_degree: DegreeLevel | None = None


class CriteriaSuggestion(BaseModel):
    criteria: list[Criterion] = Field(min_length=1, max_length=15)
    hard_filters: HardFilters = Field(default_factory=HardFilters)


def _to_str(v: object) -> object:
    # Models sometimes return years as numbers (2017) instead of strings.
    return str(v) if isinstance(v, int | float) and not isinstance(v, bool) else v


class Experience(BaseModel):
    title: str = ""
    company: str = ""
    start: str | None = None  # YYYY-MM or YYYY
    end: str | None = None  # YYYY-MM, YYYY or "present"
    summary: str = ""

    _coerce = field_validator("start", "end", mode="before")(_to_str)


class Education(BaseModel):
    school: str = ""
    degree: str = ""
    degree_level: DegreeLevel = "none"
    major: str = ""
    year: str | None = None

    _coerce = field_validator("year", mode="before")(_to_str)


class Profile(BaseModel):
    cv_language: str = Field(default="vi", max_length=10)
    headline: str = ""
    total_years_experience: float | None = Field(default=None, ge=0, le=60)
    location: str = ""
    highest_degree: DegreeLevel = "none"
    skills: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)


class CriterionScore(BaseModel):
    criterion_id: str
    score: int = Field(ge=0, le=10)
    reason: str = ""
    evidence: str = ""


class ParseScoreOutput(BaseModel):
    profile: Profile
    scores: list[CriterionScore]
    summary: str = ""
