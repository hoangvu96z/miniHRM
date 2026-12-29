import io
import uuid
from typing import Any

import docx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.features.training import service as svc
from app.features.training import tasks as training_tasks
from app.features.training.service import GeneratedQuiz
from tests.conftest import make_client, register
from tests.features.test_performance import add_staff

TEXT = (
    "Quy trình bán hàng: nhân viên chào khách trong 30 giây đầu tiên. "
    "Sau đó tìm hiểu nhu cầu của khách hàng và giới thiệu sản phẩm phù hợp nhất. "
    "Khi khách đồng ý mua, nhân viên xuất hóa đơn và cảm ơn khách. "
    "Mọi khiếu nại phải được báo cho quản lý cửa hàng trong vòng một giờ. "
    "Hàng đổi trả phải còn nguyên tem mác và có hóa đơn đi kèm trong vòng bảy ngày."
)


def make_docx(text: str = TEXT) -> bytes:
    d = docx.Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def fake_quiz(ctx: Any, system: str, user: str, schema: Any) -> Any:
    qs = [
        {
            "question": f"Câu {i}?",
            "options": ["A", "B", "C", "D"],
            "correct_index": i % 4,
            "source_quote": "chào khách trong 30 giây",
        }
        for i in range(10)
    ]
    return GeneratedQuiz.model_validate({"questions": qs}), "fake"


def upload(c: TestClient, content: bytes | None = None, name: str = "quy-trinh.docx") -> Any:
    return c.post(
        "/api/training/courses",
        data={"title": "Quy trình bán hàng"},
        files={"file": (name, content if content is not None else make_docx())},
    )


def run_generation(db: Session, company_id: uuid.UUID, course_id: str) -> None:
    training_tasks.training_generate(db, company_id, {"course_id": course_id})
    db.commit()


def test_full_quiz_flow(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.features.training.service.complete_json", fake_quiz)
    me = register(client, "hr@example.com")
    emp_id, staff = add_staff(client, "s@example.com", "Nhân Viên")
    r = upload(client)
    assert r.status_code == 201, r.text
    course = r.json()
    assert course["status"] == "generating"
    run_generation(db, uuid.UUID(str(me["company_id"])), course["id"])

    detail = client.get(f"/api/training/courses/{course['id']}").json()
    assert detail["status"] == "draft" and len(detail["questions"]) == 10
    assert detail["questions"][0]["source_quote"]

    # employee cannot see it before publish/assign
    assert staff.get(f"/api/training/my/{course['id']}").status_code == 404
    assert (
        client.post(
            f"/api/training/courses/{course['id']}/assign", json={"employee_ids": [emp_id]}
        ).status_code
        == 400
    )

    edited = detail["questions"][:5]
    r = client.put(f"/api/training/courses/{course['id']}/questions", json={"questions": edited})
    assert r.status_code == 200 and len(r.json()["questions"]) == 5
    assert (
        client.post(f"/api/training/courses/{course['id']}/publish").json()["status"] == "published"
    )
    assert (
        client.post(
            f"/api/training/courses/{course['id']}/assign", json={"employee_ids": [emp_id]}
        ).json()["assigned"]
        == 1
    )

    mine = staff.get("/api/training/my").json()
    assert [m["course_id"] for m in mine] == [course["id"]]
    quiz = staff.get(f"/api/training/my/{course['id']}").json()
    assert len(quiz["questions"]) == 5
    assert "correct_index" not in quiz["questions"][0]

    answers = [q["correct_index"] for q in edited]
    answers[0] = (answers[0] + 1) % 4  # one wrong
    r = staff.post(f"/api/training/my/{course['id']}/attempt", json={"answers": answers})
    assert r.status_code == 201, r.text
    assert (r.json()["score"], r.json()["total"]) == (4, 5)
    assert r.json()["details"][0]["is_correct"] is False

    res = client.get(f"/api/training/courses/{course['id']}/results").json()
    assert res[0]["best_score"] == 4 and res[0]["attempts"] == 1
    assert staff.get(f"/api/training/courses/{course['id']}/results").status_code == 403
    assert staff.get("/api/training/my").json()[0]["best_score"] == 4


def test_isolation(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.features.training.service.complete_json", fake_quiz)
    me = register(client, "a@example.com")
    emp_id, _ = add_staff(client, "s@example.com", "Nhân Viên")
    course = upload(client).json()
    run_generation(db, uuid.UUID(str(me["company_id"])), course["id"])
    client.post(f"/api/training/courses/{course['id']}/publish")

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    cid = course["id"]
    assert other.get(f"/api/training/courses/{cid}").status_code == 404
    assert other.post(f"/api/training/courses/{cid}/publish").status_code == 404
    assert (
        other.post(
            f"/api/training/courses/{cid}/assign", json={"employee_ids": [emp_id]}
        ).status_code
        == 404
    )
    assert (
        other.put(f"/api/training/courses/{cid}/questions", json={"questions": []}).status_code
        == 404
    )
    assert other.get(f"/api/training/courses/{cid}/results").status_code == 404
    assert other.post(f"/api/training/courses/{cid}/regenerate").status_code == 404
    assert other.get(f"/api/training/my/{cid}").status_code == 404
    assert other.get("/api/training/courses").json() == []
    # own course, foreign employee
    mine = upload(other).json()
    assert (
        other.post(
            f"/api/training/courses/{mine['id']}/assign", json={"employee_ids": [emp_id]}
        ).status_code
        == 400
    )


def test_bad_inputs(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.features.training.service.complete_json", fake_quiz)
    me = register(client, "a@example.com")
    emp_id, staff = add_staff(client, "s@example.com", "Nhân Viên")
    assert upload(client, b"just plain text", "a.txt").status_code == 400

    course = upload(client).json()
    run_generation(db, uuid.UUID(str(me["company_id"])), course["id"])
    cid = course["id"]
    bad_q = {"question": "Q", "options": ["A", "B"], "correct_index": 5}
    assert (
        client.put(
            f"/api/training/courses/{cid}/questions", json={"questions": [bad_q]}
        ).status_code
        == 400
    )
    assert (
        client.put(f"/api/training/courses/{cid}/questions", json={"questions": []}).status_code
        == 200
    )
    assert client.post(f"/api/training/courses/{cid}/publish").status_code == 400  # no questions
    client.post(f"/api/training/courses/{cid}/regenerate")
    run_generation(db, uuid.UUID(str(me["company_id"])), cid)
    client.post(f"/api/training/courses/{cid}/publish")
    client.post(f"/api/training/courses/{cid}/assign", json={"employee_ids": [emp_id]})
    assert staff.post(f"/api/training/my/{cid}/attempt", json={"answers": [0]}).status_code == 400
    assert (
        staff.post(f"/api/training/my/{cid}/attempt", json={"answers": [9] * 10}).status_code == 400
    )
    assert (
        staff.post(
            "/api/training/courses", data={"title": "x"}, files={"file": ("a.pdf", b"%PDF")}
        ).status_code
        == 403
    )


def test_short_document_fails_course(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.features.training.service.complete_json", fake_quiz)
    me = register(client, "a@example.com")
    course = upload(client, make_docx("Quá ngắn.")).json()
    run_generation(db, uuid.UUID(str(me["company_id"])), course["id"])
    got = client.get(f"/api/training/courses/{course['id']}").json()
    assert got["status"] == "failed" and got["error"]
    assert svc.QUESTION_COUNT == 10
