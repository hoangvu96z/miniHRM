"""M4: remove candidate PII before text is sent to an LLM.

Returns the redacted text plus the extracted name/email/phone so they can be stored encrypted.
"""

import re
from dataclasses import dataclass

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Vietnamese mobile/landline: 0xxxxxxxxx or +84 xxxxxxxxx, with optional separators.
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-()]*\d){8,10}(?!\d)")
URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:facebook|fb|linkedin|zalo|instagram|tiktok)\.(?:com|me|vn)/\S+",
    re.IGNORECASE,
)

_LABEL = r"\s*[:：\-]?\s*"
NAME_LABEL_RE = re.compile(
    r"(?im)^\s*(?:họ\s*(?:và)?\s*tên|tên|full\s*name|name)" + _LABEL + r"(.+)$"
)
ADDRESS_LABEL_RE = re.compile(
    r"(?im)^(\s*(?:địa\s*chỉ|nơi\s*ở|chỗ\s*ở|address|quê\s*quán)" + _LABEL + r")(.+)$"
)
DOB_LABEL_RE = re.compile(
    r"(?im)^(\s*(?:ngày\s*sinh|năm\s*sinh|sinh\s*ngày|date\s*of\s*birth|dob|birthday)"
    + _LABEL
    + r")(.+)$"
)

_NAME_WORD = re.compile(r"^[A-ZÀ-Ỹ][a-zà-ỹ]*$|^[A-ZÀ-Ỹ]+$")
_STOP_LINES = {
    "curriculum vitae",
    "cv",
    "resume",
    "sơ yếu lý lịch",
    "hồ sơ ứng viên",
    "thông tin cá nhân",
}


def _city_only(address: str) -> str:
    """Keep only the last part (province/city) so location filters still work."""
    parts = [p.strip() for p in re.split(r"[,\-–]", address) if p.strip()]
    city = parts[-1] if len(parts) > 1 else ""
    if not city or any(ch.isdigit() for ch in city) or len(city) > 40:
        return "[ADDRESS]"
    return f"[ADDRESS], {city}"


@dataclass
class Redacted:
    text: str
    name: str | None
    email: str | None
    phone: str | None


# Words that mark a job title or section heading, not a person's name.
_TITLE_WORDS = {
    "accountant",
    "accounting",
    "analyst",
    "assistant",
    "associate",
    "consultant",
    "coordinator",
    "designer",
    "developer",
    "director",
    "engineer",
    "executive",
    "information",
    "intern",
    "manager",
    "marketing",
    "officer",
    "representative",
    "sales",
    "senior",
    "specialist",
    "summary",
    "supervisor",
    "technician",
    "technology",
    "profile",
    "experience",
    "objective",
    "qualifications",
    "overview",
    "career",
    "core",
    "management",
    "financial",
    "professional",
    "skills",
    "highlights",
    "education",
    "accomplishments",
    "competencies",
    "resume",
    "kế",
    "toán",
    "nhân",
    "viên",
    "chuyên",
    "trưởng",
    "phòng",
    "giám",
    "đốc",
    "thực",
    "tập",
    "sinh",
    "kinh",
    "nghiệm",
    "mục",
    "tiêu",
    "kỹ",
    "năng",
    "học",
    "vấn",
    "thông",
    "tin",
}


def _looks_like_name(line: str) -> bool:
    words = line.split()
    if not 2 <= len(words) <= 5 or any(ch.isdigit() for ch in line):
        return False
    if any(w.lower().strip(",.:|") in _TITLE_WORDS for w in words):
        return False
    return all(_NAME_WORD.match(w) for w in words)


def guess_name(text: str) -> str | None:
    m = NAME_LABEL_RE.search(text[:3000])
    if m:
        value = m.group(1).strip().strip("|").strip()
        if 2 <= len(value.split()) <= 6 and not any(ch.isdigit() for ch in value):
            return value
    for line in text.splitlines()[:15]:
        line = line.strip()
        if not line or line.lower() in _STOP_LINES:
            continue
        if _looks_like_name(line):
            return line
    return None


def _name_variants(name: str) -> list[str]:
    variants = {name, name.upper(), name.title()}
    return sorted(variants, key=len, reverse=True)


def redact(text: str) -> Redacted:
    name = guess_name(text)
    emails = EMAIL_RE.findall(text)
    phones = PHONE_RE.findall(text)

    out = URL_RE.sub("[URL]", text)
    out = EMAIL_RE.sub("[EMAIL]", out)
    out = PHONE_RE.sub("[PHONE]", out)
    out = ADDRESS_LABEL_RE.sub(lambda m: m.group(1) + _city_only(m.group(2)), out)
    out = DOB_LABEL_RE.sub(lambda m: m.group(1) + "[DOB]", out)
    if name:
        for variant in _name_variants(name):
            out = re.sub(re.escape(variant), "[NAME]", out, flags=re.IGNORECASE)
    return Redacted(
        text=out,
        name=name,
        email=emails[0] if emails else None,
        phone=phones[0].strip() if phones else None,
    )
