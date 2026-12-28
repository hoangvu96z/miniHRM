"""M9: export the ranked list to Excel."""

import io
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models import Job
from app.modules import candidates

STATUS_LABELS = {"new": "Mới", "shortlisted": "Đã chọn", "rejected": "Loại"}
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _safe(value: object) -> object:
    # Prevent spreadsheet formula injection from CV content.
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def export_job(db: Session, job: Job) -> bytes:
    rows, _ = candidates.list_for_job(db, job, limit=10_000, hide_duplicates=False)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Ung vien"
    crit_names = [c["name"] for c in job.criteria]
    headers = [
        "Hạng",
        "Điểm",
        "Đạt lọc cứng",
        "Họ tên",
        "Email",
        "SĐT",
        "Số năm KN",
        "Nơi ở",
        "Kỹ năng",
        "Trạng thái",
        "Trùng",
        "Tóm tắt",
        *crit_names,
        "Ghi chú",
        "File",
        "Ngày tải",
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for rank, r in enumerate(rows, start=1):
        profile = r.candidate.profile or {}
        by_id = {b["criterion_id"]: b["score"] for b in (r.score.breakdown if r.score else [])}
        ws.append(
            [
                _safe(v)
                for v in [
                    rank,
                    r.score.total if r.score else None,
                    ("Đạt" if r.score.passed_hard_filter else "Không đạt") if r.score else "",
                    r.name or "",
                    r.email or "",
                    r.phone or "",
                    profile.get("total_years_experience"),
                    profile.get("location", ""),
                    ", ".join(profile.get("skills", [])[:15]),
                    STATUS_LABELS.get(r.candidate.status, r.candidate.status),
                    "Có" if r.candidate.duplicate_of_id else "",
                    r.score.summary if r.score else "",
                    *[by_id.get(c["id"]) for c in job.criteria],
                    r.candidate.note,
                    r.file.original_name,
                    r.candidate.created_at.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M"),
                ]
            ]
        )
    widths = {"D": 24, "E": 28, "F": 14, "I": 40, "L": 60}
    for i in range(1, len(headers) + 1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = widths.get(letter, 14)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=cell.column_letter in ("I", "L"))
    ws.freeze_panes = "E2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
