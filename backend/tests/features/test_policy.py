import io
import uuid
from typing import Any

import docx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.policy import retrieval, service
from app.features.policy.schemas import PolicyAnswer, Quote
from app.models import Company
from tests.conftest import make_client, register

LEAVE = (
    "Nhân viên chính thức được nghỉ phép năm 12 ngày mỗi năm "
    "và phải báo trước cho quản lý ít nhất 3 ngày làm việc."
)
POLICY_PARAS = [
    "Chương 1. Thời giờ làm việc. Giờ làm việc từ 8h00 đến 17h00, "
    "từ thứ Hai đến thứ Sáu, nghỉ trưa một tiếng.",
    LEAVE,
    "Chương 3. Thanh toán chi phí. Chi phí công tác phải có hóa đơn hợp lệ "
    "và nộp cho kế toán trong vòng 5 ngày.",
    "Chương 4. Lương thưởng. Lương được trả vào ngày mùng 5 hằng tháng qua chuyển khoản ngân hàng.",
]


def _docx() -> bytes:
    d = docx.Document()
    for p in POLICY_PARAS:
        d.add_paragraph(p)
        d.add_paragraph("")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _index(db: Session, doc_id: str) -> None:
    cid = db.scalar(select(Company.id).order_by(Company.name))
    assert cid is not None
    service.index_document(db, cid, uuid.UUID(doc_id))
    db.expire_all()


def _upload(client: Any, db: Session, name: str = "noi-quy.docx") -> dict[str, Any]:
    r = client.post(
        "/api/policy/documents", files={"file": (name, _docx())}, data={"title": "Nội quy"}
    )
    assert r.status_code == 202, r.text
    doc = r.json()
    assert doc["status"] == "processing"
    _index(db, doc["id"])
    return client.get(f"/api/policy/documents/{doc['id']}").json()


def _staff(client: Any, email: str) -> Any:
    emp = client.post("/api/employees", json={"full_name": "NV", "work_email": email}).json()
    pw = client.post(f"/api/employees/{emp['id']}/invite", json={"role": "employee"}).json()
    staff = make_client()
    assert (
        staff.post(
            "/api/auth/login", json={"email": email, "password": pw["temporary_password"]}
        ).status_code
        == 200
    )
    return staff


def test_retrieval_ranks_relevant_chunk_without_accents() -> None:
    docs = ["Giờ làm việc từ 8h đến 17h", LEAVE, "Lương trả ngày mùng 5"]
    top = retrieval.rank("xin nghi phep nam bao nhieu ngay", docs)
    assert top and top[0][0] == 1
    assert retrieval.rank("zzzz qqqq", docs) == []


def test_upload_index_ask_and_faq(
    client: Any, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "a@example.com")
    doc = _upload(client, db)
    assert doc["status"] == "ready" and doc["chunk_count"] >= 1
    staff = _staff(client, "s@example.com")
    assert staff.get("/api/policy/status").json() == {"ready_documents": 1}

    seen: dict[str, str] = {}

    def fake(ctx: Any, system: str, user: str, schema: Any) -> tuple[PolicyAnswer, str]:
        seen["user"] = user
        return (
            PolicyAnswer(
                found=True,
                answer="Bạn được nghỉ 12 ngày mỗi năm.",
                quotes=[
                    Quote(source=1, text="nghỉ phép năm 12 ngày mỗi năm"),
                    Quote(source=1, text="câu bịa không có trong nội quy"),
                    Quote(source=9, text="x"),
                ],
            ),
            "m",
        )

    monkeypatch.setattr("app.features.policy.service.complete_json", fake)
    for _ in range(2):
        r = staff.post(
            "/api/policy/ask", json={"question": "Một năm tôi được nghỉ phép mấy ngày? 0912345678"}
        )
        assert r.status_code == 200, r.text
    body = r.json()
    assert body["answered"] and body["answer"].startswith("Bạn được nghỉ 12")
    assert [s["quote"] for s in body["sources"]] == ["nghỉ phép năm 12 ngày mỗi năm"]
    assert body["sources"][0]["document_title"] == "Nội quy"
    assert "0912345678" not in seen["user"]  # question is redacted before the LLM

    qs = client.get("/api/policy/questions").json()
    assert len(qs) == 2
    assert client.get("/api/policy/faq").json()[0]["count"] == 2
    assert staff.get("/api/policy/questions").status_code == 403
    assert staff.get("/api/policy/faq").status_code == 403


def test_question_without_match_skips_llm(
    client: Any, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "a@example.com")

    def never(*a: Any, **k: Any) -> Any:
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr("app.features.policy.service.complete_json", never)
    r = client.post("/api/policy/ask", json={"question": "Công ty có bao nhiêu xe hơi?"})
    assert r.status_code == 200 and r.json()["answered"] is False and r.json()["sources"] == []
    _upload(client, db)
    r = client.post("/api/policy/ask", json={"question": "zzzz qqqq"})
    assert r.json()["answered"] is False


def test_bad_input(client: Any) -> None:
    register(client, "a@example.com")
    assert (
        client.post("/api/policy/documents", files={"file": ("x.pdf", b"hello world")}).status_code
        == 400
    )
    assert client.post("/api/policy/ask", json={"question": "a"}).status_code == 422
    staff = _staff(client, "s@example.com")
    assert (
        staff.post("/api/policy/documents", files={"file": ("x.docx", _docx())}).status_code == 403
    )
    assert staff.get("/api/policy/documents").status_code == 403


def test_document_delete_and_isolation(
    client: Any, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "a@example.com")
    doc = _upload(client, db)
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/policy/documents").json() == []
    assert other.get(f"/api/policy/documents/{doc['id']}").status_code == 404
    assert other.delete(f"/api/policy/documents/{doc['id']}").status_code == 404
    assert other.get("/api/policy/status").json() == {"ready_documents": 0}

    def never(*a: Any, **k: Any) -> Any:
        raise AssertionError("company X has no documents, LLM must not be called")

    monkeypatch.setattr("app.features.policy.service.complete_json", never)
    r = other.post("/api/policy/ask", json={"question": "Nghỉ phép năm bao nhiêu ngày?"})
    assert r.json()["answered"] is False
    assert client.get("/api/policy/questions").json() == []

    assert client.delete(f"/api/policy/documents/{doc['id']}").status_code == 204
    assert client.get("/api/policy/documents").json() == []
