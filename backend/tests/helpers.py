"""Builders for fake CV files and fake AI responses. No real candidate data."""

import io
from typing import Any

import docx

from app.ai.schemas import CriteriaSuggestion, ParseScoreOutput

FAKE_CV_VI = """Nguyễn Văn An
Email: an.nguyen@example.com
Điện thoại: 0912 345 678
Địa chỉ: 12 Lê Lợi, Quận 1, TP HCM
Ngày sinh: 01/02/1995

KINH NGHIỆM
Kế toán tổng hợp - Công ty ABC (03/2019 - nay)
- Lập báo cáo thuế GTGT hàng tháng, quyết toán thuế TNDN
- Sử dụng phần mềm MISA thành thạo

HỌC VẤN
Đại học Kinh tế TP HCM - Cử nhân Kế toán (2017)

KỸ NĂNG
Excel nâng cao, MISA, tiếng Anh giao tiếp
"""


def docx_bytes(text: str) -> bytes:
    d = docx.Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def pdf_bytes(lines: list[str]) -> bytes:
    """Minimal single-page PDF with ASCII text (Helvetica)."""
    content = (
        "BT /F1 11 Tf 50 780 Td 14 TL "
        + " ".join(
            "(" + ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") '"
            for ln in lines
        )
        + " ET"
    )
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1"))
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return out.getvalue()


CRITERIA = [
    {"id": "tax", "name": "Kinh nghiệm thuế", "description": "", "kind": "must", "weight": 5},
    {"id": "misa", "name": "Dùng MISA", "description": "", "kind": "must", "weight": 3},
    {"id": "english", "name": "Tiếng Anh", "description": "", "kind": "nice", "weight": 2},
]


def fake_parse_score(**overrides: Any) -> ParseScoreOutput:
    data: dict[str, Any] = {
        "profile": {
            "cv_language": "vi",
            "headline": "Kế toán tổng hợp",
            "total_years_experience": 5,
            "location": "TP HCM",
            "highest_degree": "bachelor",
            "skills": ["tax accounting", "misa", "excel"],
            "languages": ["vietnamese", "english"],
            "experiences": [],
            "education": [],
        },
        "scores": [
            {
                "criterion_id": "tax",
                "score": 9,
                "reason": "Có",
                "evidence": "báo cáo thuế GTGT hàng tháng",
            },
            {
                "criterion_id": "misa",
                "score": 8,
                "reason": "Có",
                "evidence": "phần mềm MISA thành thạo",
            },
            {
                "criterion_id": "english",
                "score": 6,
                "reason": "Có",
                "evidence": "câu không có trong CV",
            },
        ],
        "summary": "Ứng viên phù hợp.",
    }
    data.update(overrides)
    return ParseScoreOutput.model_validate(data)


def fake_criteria() -> CriteriaSuggestion:
    return CriteriaSuggestion.model_validate(
        {
            "criteria": CRITERIA,
            "hard_filters": {"min_years_experience": 2, "locations": ["Hồ Chí Minh"]},
        }
    )
