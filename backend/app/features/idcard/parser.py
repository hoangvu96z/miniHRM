"""Turn OCR text of a Vietnamese citizen ID card into fields, in plain code.

Personal data must not reach an LLM (steering: security-privacy), so the OCR text is parsed
with rules instead of a second model call.
"""

import re
import unicodedata
from datetime import date

from pydantic import BaseModel


class CardFields(BaseModel):
    id_number: str | None = None
    full_name: str | None = None
    birth_date: date | None = None
    sex: str | None = None
    nationality: str | None = None
    hometown: str | None = None
    address: str | None = None
    issue_date: date | None = None


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()


# field -> label patterns on folded text (Vietnamese label, English label)
LABELS: dict[str, re.Pattern[str]] = {
    "full_name": re.compile(r"(ho va ten|ho, chu dem va ten|full name)"),
    "birth_date": re.compile(r"(ngay sinh|date of birth)"),
    "sex": re.compile(r"(gioi tinh|sex)\b"),
    "nationality": re.compile(r"(quoc tich|nationality)"),
    "hometown": re.compile(r"(que quan|place of origin)"),
    "address": re.compile(r"(noi thuong tru|place of residence|noi cu tru)"),
    "issue_date": re.compile(r"(ngay, thang, nam|ngay cap|date of issue|date, month, year)"),
}
STOP = re.compile(r"(co gia tri den|date of expiry|dac diem|personal identification|ngay, thang)")
DATE_RE = re.compile(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4})")
ID_RE = re.compile(r"(?<!\d)(\d{12}|\d{9})(?!\d)")


def _date(s: str) -> date | None:
    m = DATE_RE.search(s)
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _value_after_label(line: str, pattern: re.Pattern[str]) -> str:
    """Text that follows the label on the same line, after an optional ':' or '/' label."""
    folded = fold(line)
    m = pattern.search(folded)
    if not m:
        return ""
    # Folding keeps string length (NFD marks removed, đ -> d), so use the same offset
    # on the original; recompute by folding prefix lengths for safety.
    rest = line[len(_unfold_prefix(line, m.end())) :]
    # drop a second (English) label such as "/ Full name:"
    rest = re.sub(r"^[\s:/.\-]*", "", rest)
    if ":" in rest[:40] and not re.search(r"\d", rest[: rest.index(":")]):
        rest = rest.split(":", 1)[1]
    return rest.strip(" :/.-\t")


def _unfold_prefix(line: str, folded_end: int) -> str:
    """Longest prefix of `line` whose folded form has `folded_end` characters."""
    out = ""
    n = 0
    for ch in line:
        if n >= folded_end:
            break
        out += ch
        n += len(fold(ch))
    return out


def parse_card_text(text: str) -> CardFields:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    out = CardFields()
    m = ID_RE.search(re.sub(r"(?<=\d)[ .](?=\d)", "", text))
    if m:
        out.id_number = m.group(1)
    for i, line in enumerate(lines):
        f = fold(line)
        for field, pat in LABELS.items():
            if not pat.search(f):
                continue
            value = _value_after_label(line, pat)
            nxt: list[str] = []
            j = i + 1
            while not value or field in ("hometown", "address"):
                if j >= len(lines) or j > i + 3:
                    break
                cand = lines[j]
                cf = fold(cand)
                if pat.search(cf) and not _value_after_label(cand, pat):
                    j += 1  # English twin of the label on its own line
                    continue
                if any(p.search(cf) for p in LABELS.values()) or STOP.search(cf):
                    break
                nxt.append(cand)
                j += 1
                if field not in ("hometown", "address"):
                    break
            if nxt:
                value = (value + " " + " ".join(nxt)).strip()
            _assign(out, field, value)
    return out


def _assign(out: CardFields, field: str, value: str) -> None:
    if not value:
        return
    if field in ("birth_date", "issue_date"):
        d = _date(value)
        if d and getattr(out, field) is None:
            setattr(out, field, d)
    elif field == "sex":
        v = fold(value)
        out.sex = out.sex or (
            "Nam" if v.startswith("nam") else "Nữ" if v.startswith("nu") else None
        )
    elif getattr(out, field) is None:
        setattr(out, field, value[:300])
