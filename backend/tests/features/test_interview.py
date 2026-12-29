import io
import uuid
from typing import Any

import docx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.interview.service import QuestionsOutput
from app.models import Candidate, Company, CvFile, Job, Notification, Score
from app.registry import TASKS
from app.security import encrypt
from tests.conftest import make_client, register
from tests.helpers import CRITERIA

NAME, EMAIL, PHONE = "Nguyễn Văn Secret", "secret.cand@example.com", "0987654321"


def seed_candidate(db: Session, company_id: uuid.UUID, total: float = 80) -> tuple[Job, Candidate]:
    job = Job(company_id=company_id, title="Kế toán tổng hợp", criteria=CRITERIA)
    db.add(job)
    db.flush()
    cv = CvFile(
        company_id=company_id,
        job_id=job.id,
        original_name="a.pdf",
        storage_path="x",
        mime="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
    )
    db.add(cv)
    db.flush()
    cand = Candidate(
        company_id=company_id,
        job_id=job.id,
        cv_file_id=cv.id,
        name_enc=encrypt(NAME),
        email_enc=encrypt(EMAIL),
        phone_enc=encrypt(PHONE),
        profile={"headline": "Kế toán", "skills": ["excel"], "experiences": []},
    )
    db.add(cand)
    db.flush()
    db.add(
        Score(
            company_id=company_id,
            candidate_id=cand.id,
            job_id=job.id,
            total=total,
            passed_hard_filter=True,
            hard_filter_reasons=[],
            model="m",
            criteria_version=1,
            breakdown=[
                {
                    "criterion_id": "tax",
                    "name": "Kinh nghiệm thuế",
                    "weight": 5,
                    "score": 9,
                    "reason": "ok",
                },
                {
                    "criterion_id": "misa",
                    "name": "Dùng MISA",
                    "weight": 3,
                    "score": 2,
                    "reason": "thiếu",
                },
            ],
        )
    )
    db.commit()
    return job, cand


def test_questions_without_pii_and_isolation(client: Any, db: Session, monkeypatch: Any) -> None:
    register(client, "a@example.com")
    cid = db.scalars(select(Company.id)).one()
    job, cand = seed_candidate(db, cid)
    prompts: list[str] = []

    def fake(ctx: Any, system: str, user: str, schema: Any) -> Any:
        prompts.append(system + user)
        return QuestionsOutput.model_validate(
            {"questions": [{"criterion_id": "misa", "question": "Bạn dùng MISA thế nào?"}]}
        ), "fake"

    monkeypatch.setattr("app.features.interview.service.complete_json", fake)

    top = client.get(f"/api/interview/jobs/{job.id}/top-candidates").json()
    assert (
        top[0]["name"] == NAME and top[0]["gaps"][0] == "Dùng MISA" and not top[0]["has_questions"]
    )

    r = client.post(
        f"/api/interview/jobs/{job.id}/questions", json={"candidate_ids": [str(cand.id)]}
    )
    assert r.status_code == 202 and r.json()["queued"] == 1
    TASKS["interview_questions"](db, cid, {"candidate_ids": [str(cand.id)]})
    db.commit()
    TASKS["interview_questions"](db, cid, {"candidate_ids": [str(cand.id)]})  # idempotent
    db.commit()

    assert prompts and all(p_ not in prompts[0] for p_ in (NAME, EMAIL, PHONE))
    q = client.get(f"/api/interview/candidates/{cand.id}/questions").json()
    assert q["questions"][0]["criterion"] == "Dùng MISA"
    assert client.get(f"/api/interview/jobs/{job.id}/top-candidates").json()[0]["has_questions"]

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/interview/jobs/{job.id}/top-candidates").status_code == 404
    assert other.get(f"/api/interview/candidates/{cand.id}/questions").status_code == 404
    assert (
        other.post(
            f"/api/interview/jobs/{job.id}/questions", json={"candidate_ids": [str(cand.id)]}
        ).status_code
        == 404
    )


def test_questions_bad_input(client: Any, db: Session) -> None:
    register(client, "a@example.com")
    cid = db.scalars(select(Company.id)).one()
    job, _ = seed_candidate(db, cid)
    assert (
        client.post(
            f"/api/interview/jobs/{job.id}/questions", json={"candidate_ids": []}
        ).status_code
        == 422
    )
    r = client.post(
        f"/api/interview/jobs/{job.id}/questions", json={"candidate_ids": [str(uuid.uuid4())]}
    )
    assert r.status_code == 400


def test_schedule_invite_and_templates(client: Any, db: Session) -> None:
    register(client, "a@example.com")
    cid = db.scalars(select(Company.id)).one()
    job, cand = seed_candidate(db, cid)
    emp = client.post("/api/employees", json={"full_name": "Sếp A"}).json()
    r = client.post(
        "/api/interview/schedules",
        json={
            "candidate_id": str(cand.id),
            "scheduled_at": "2030-01-15T02:30:00Z",
            "location": "Phòng họp 2",
            "interviewer_id": emp["id"],
        },
    )
    assert r.status_code == 201, r.text
    sch = r.json()
    assert sch["interviewer_name"] == "Sếp A" and sch["candidate_name"] == NAME

    r = client.post(
        f"/api/interview/schedules/{sch['id']}/send-invite", json={"channels": ["email", "zalo"]}
    )
    assert r.status_code == 200 and sorted(r.json()["queued"]) == ["email", "zalo"]
    notes = {
        n.channel: n for n in db.scalars(select(Notification).where(Notification.company_id == cid))
    }
    assert NAME in notes["email"].body and "09:30 15/01/2030" in notes["email"].body
    assert "Phòng họp 2" in notes["zalo"].body and "{" not in notes["zalo"].body
    assert notes["email"].recipient == EMAIL and notes["zalo"].recipient == PHONE
    # same schedule again: deduped, nothing queued
    assert (
        client.post(
            f"/api/interview/schedules/{sch['id']}/send-invite", json={"channels": ["email"]}
        ).status_code
        == 400
    )

    # custom template replaces default
    put = client.put(
        "/api/interview/templates",
        json={"kind": "invite_zalo", "subject": "", "body": "Mời {ten_ung_vien} lúc {thoi_gian}"},
    )
    assert put.status_code == 200
    items = {t["kind"]: t for t in client.get("/api/interview/templates").json()["items"]}
    assert items["invite_zalo"]["body"].startswith("Mời ")
    assert (
        client.put("/api/interview/templates", json={"kind": "nope", "body": "x"}).status_code
        == 400
    )

    p = client.patch(f"/api/interview/schedules/{sch['id']}", json={"status": "done"})
    assert p.json()["status"] == "done"
    assert len(client.get(f"/api/interview/schedules?job_id={job.id}").json()) == 1

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/interview/schedules").json() == []
    assert (
        other.patch(f"/api/interview/schedules/{sch['id']}", json={"status": "done"}).status_code
        == 404
    )
    assert (
        other.post(
            f"/api/interview/schedules/{sch['id']}/send-invite", json={"channels": ["email"]}
        ).status_code
        == 404
    )
    assert (
        other.post(
            "/api/interview/schedules",
            json={"candidate_id": str(cand.id), "scheduled_at": "2030-01-15T02:30:00Z"},
        ).status_code
        == 404
    )


def test_offer_docx_and_send(client: Any, db: Session) -> None:
    register(client, "a@example.com", company="Công ty ABC")
    cid = db.scalars(select(Company.id)).one()
    _, cand = seed_candidate(db, cid)
    r = client.post(
        "/api/interview/offers",
        json={"candidate_id": str(cand.id), "salary": "15.000.000 VND", "start_date": "2030-02-01"},
    )
    assert r.status_code == 201, r.text
    offer = r.json()
    assert (
        NAME in offer["body"] and "15.000.000" in offer["body"] and "Công ty ABC" in offer["body"]
    )

    d = client.get(f"/api/interview/offers/{offer['id']}/docx")
    assert d.status_code == 200 and "wordprocessingml" in d.headers["content-type"]
    text = "\n".join(p.text for p in docx.Document(io.BytesIO(d.content)).paragraphs)
    assert "01/02/2030" in text and NAME in text

    assert client.post(f"/api/interview/offers/{offer['id']}/send").json()["sent_at"]
    assert db.scalar(select(Notification).where(Notification.subject.like("Thư mời nhận việc%")))

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/interview/offers/{offer['id']}/docx").status_code == 404
    assert other.post(f"/api/interview/offers/{offer['id']}/send").status_code == 404
    assert (
        other.post("/api/interview/offers", json={"candidate_id": str(cand.id)}).status_code == 404
    )


def test_employee_role_forbidden(client: Any) -> None:
    register(client, "a@example.com")
    emp = client.post(
        "/api/employees", json={"full_name": "C", "work_email": "c@example.com"}
    ).json()
    temp = client.post(f"/api/employees/{emp['id']}/invite", json={"role": "employee"}).json()
    staff = make_client()
    staff.post(
        "/api/auth/login", json={"email": "c@example.com", "password": temp["temporary_password"]}
    )
    assert staff.get("/api/interview/templates").status_code == 403
    assert staff.get("/api/interview/schedules").status_code == 403
