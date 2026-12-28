"""M7: hard filters evaluated in code on the parsed profile."""

import unicodedata

from app.ai.schemas import DEGREE_RANK, HardFilters, Profile

DEGREE_LABELS = {
    "none": "không yêu cầu",
    "high_school": "THPT",
    "college": "Cao đẳng",
    "bachelor": "Đại học",
    "master": "Thạc sĩ",
    "phd": "Tiến sĩ",
}


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.casefold()).replace("đ", "d")
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").strip()


_CITY_ALIASES = {
    "ho chi minh": ["hcm", "tp hcm", "tphcm", "sai gon", "saigon", "ho chi minh"],
    "ha noi": ["ha noi", "hanoi", "hn"],
    "da nang": ["da nang", "danang"],
}


def _location_matches(wanted: str, actual: str) -> bool:
    w, a = _fold(wanted), _fold(actual)
    if w in a:
        return True
    for key, aliases in _CITY_ALIASES.items():
        if w == key or w in aliases:
            return any(alias in a for alias in aliases)
    return False


def evaluate(filters: HardFilters, profile: Profile) -> tuple[bool, list[str]]:
    """Returns (passed, reasons). Unknown values do not fail a filter; they add a note."""
    passed = True
    reasons: list[str] = []
    years = profile.total_years_experience
    if filters.min_years_experience is not None:
        if years is None:
            reasons.append("Chưa rõ số năm kinh nghiệm")
        elif years < filters.min_years_experience:
            passed = False
            reasons.append(
                f"Kinh nghiệm {years:g} năm, yêu cầu tối thiểu {filters.min_years_experience:g}"
            )
    if (
        filters.max_years_experience is not None
        and years is not None
        and years > filters.max_years_experience
    ):
        passed = False
        reasons.append(
            f"Kinh nghiệm {years:g} năm, vượt mức tối đa {filters.max_years_experience:g}"
        )
    if filters.locations:
        if not profile.location:
            reasons.append("Chưa rõ nơi ở")
        elif not any(_location_matches(loc, profile.location) for loc in filters.locations):
            passed = False
            reasons.append(f"Nơi ở {profile.location} không thuộc khu vực yêu cầu")
    min_degree = filters.min_degree
    if min_degree and DEGREE_RANK[profile.highest_degree] < DEGREE_RANK[min_degree]:
        passed = False
        reasons.append(f"Bằng cấp thấp hơn yêu cầu ({DEGREE_LABELS[min_degree]})")
    return passed, reasons
