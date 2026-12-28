import io
import uuid
import zipfile
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.schemas import CriteriaSuggestion, ParseScoreOutput
from app.db import get_sessionmaker
from app.errors import PipelineError
from app.models import AiCall, Company, CreditLedger, CvFile, Task
from app.modules import jobs as jobs_module
from app.worker import run_one
from tests.conftest import make_client, register
from tests.helpers import (
    CRITERIA,
    FAKE_CV_VI,
    docx_bytes,
    fake_criteria,
    fake_parse_score,
    pdf_bytes,
)

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def fake_ai(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Replace the AI boundary. Records what was sent to the LLM."""
    state: dict[str, Any] = {"sent": [], "fail": None}

    def complete_json(ctx, system, user, schema):  # type: ignore[no-untyped-def]
        state["sent"].append(user)
        ctx.db.add(
            AiCall(
                company_id=ctx.company_id,
                ref_id=ctx.ref_id,
                purpose=ctx.purpose,
                kind="llm",
                provider="fake",
                model="fake",
                ok=True,
            )
        )
        if state["fail"]:
            raise state["fail"]
        if schema is CriteriaSuggestion:
            return fake_criteria(), "fake/model"
        assert schema is ParseScoreOutput
        return fake_parse_score(), "fake/model"

    def ocr_file(ctx, path, filename, mime, layout=False):  # type: ignore[no-untyped-def]
        return [FAKE_CV_VI]

    monkeypatch.setattr("app.modules.parse_score.complete_json", complete_json)
    monkeypatch.setattr("app.modules.jobs.complete_json", complete_json)

    def ocr_images(ctx, images):  # type: ignore[no-untyped-def]
        state.setdefault("ocr_pages", []).append(len(images))
        assert all(img[:3] == b"\xff\xd8\xff" for img in images)  # JPEG
        return FAKE_CV_VI

    monkeypatch.setattr("app.modules.extract.ocr_file", ocr_file)
    monkeypatch.setattr("app.modules.extract.ocr_images", ocr_images)
    return state


def drain(db: Session) -> None:
    """Run tasks like the worker does: a fresh session per task."""
    for _ in range(100):
        with get_sessionmaker()() as worker_db:
            if not run_one(worker_db):
                db.expire_all()
                return
    raise AssertionError("queue did not drain")


def make_job(c: Any, criteria: list[dict[str, Any]] | None = None) -> str:
    r = c.post("/api/jobs", json={"title": "Kế toán", "jd_text": "Cần kế toán thuế, dùng MISA"})
    assert r.status_code == 201
    job_id: str = r.json()["id"]
    r = c.put(
        f"/api/jobs/{job_id}/criteria",
        json={"criteria": criteria or CRITERIA, "hard_filters": {"min_years_experience": 2}},
    )
    assert r.status_code == 200, r.text
    return job_id


def upload(c: Any, job_id: str, files: list[tuple[str, bytes, str]]) -> Any:
    return c.post(f"/api/jobs/{job_id}/cvs", files=[("files", f) for f in files])


# ------------------------------------------------------------------ auth


def test_register_login_me_logout(client: Any) -> None:
    me = register(client, "a@example.com")
    assert me["credit_balance"] == 50
    assert client.get("/api/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401
    r = client.post("/api/auth/login", json={"email": "A@example.com", "password": "matkhau123"})
    assert r.status_code == 200
    bad = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "bad_credentials"


def test_duplicate_email(client: Any) -> None:
    register(client, "a@example.com")
    r = make_client().post(
        "/api/auth/register",
        json={"company_name": "B", "email": "a@example.com", "password": "matkhau123"},
    )
    assert r.status_code == 409


def test_csrf_header_required(client: Any) -> None:
    register(client, "a@example.com")
    r = client.post("/api/jobs", json={"title": "x"}, headers={"X-Requested-With": ""})
    assert r.status_code == 403
    r = client.post("/api/jobs", json={"title": "x"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


# ------------------------------------------------------------------ main flow


def test_full_flow_docx(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    r = upload(client, job_id, [("an.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    assert r.status_code == 202 and r.json()["accepted"] == 1

    p = client.get(f"/api/jobs/{job_id}/progress").json()
    assert p["queued"] == 1
    drain(db)
    p = client.get(f"/api/jobs/{job_id}/progress").json()
    assert p["done"] == 1 and p["failed"] == 0

    # PII never reached the LLM.
    sent = fake_ai["sent"][-1]
    for leaked in ("Nguyễn Văn An", "an.nguyen@example.com", "0912 345 678"):
        assert leaked not in sent

    items = client.get(f"/api/jobs/{job_id}/candidates").json()["items"]
    assert len(items) == 1
    cand = items[0]
    assert cand["name"] == "Nguyễn Văn An" and cand["total"] == 79.0 and cand["passed_hard_filter"]

    detail = client.get(f"/api/candidates/{cand['id']}").json()
    assert detail["email"] == "an.nguyen@example.com"
    assert {b["criterion_id"] for b in detail["breakdown"]} == {"tax", "misa", "english"}

    assert client.get("/api/me").json()["credit_balance"] == 49
    assert client.get(f"/api/candidates/{cand['id']}/file").status_code == 200

    r = client.patch(f"/api/candidates/{cand['id']}", json={"status": "shortlisted", "note": "Gọi"})
    assert r.json()["status"] == "shortlisted"

    x = client.get(f"/api/jobs/{job_id}/export.xlsx")
    assert x.status_code == 200 and x.content[:2] == b"PK"

    jobs_list = client.get("/api/jobs").json()
    assert jobs_list[0]["cv_done"] == 1 and jobs_list[0]["passed"] == 1


def test_scanned_pdf_goes_to_ocr(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    upload(client, job_id, [("scan.pdf", pdf_bytes([""]), "application/pdf")])
    drain(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None and cv.status == "done" and cv.extract_method == "ocr"


def test_duplicate_file_and_candidate(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    data = docx_bytes(FAKE_CV_VI)
    upload(client, job_id, [("a.docx", data, DOCX_MIME)])
    r = upload(client, job_id, [("a-copy.docx", data, DOCX_MIME)])
    assert r.json()["duplicates"] == ["a-copy.docx"]
    # Different file, same person (same email/phone) -> duplicate candidate.
    upload(client, job_id, [("b.docx", docx_bytes(FAKE_CV_VI + "\nThêm dòng"), DOCX_MIME)])
    drain(db)
    shown = client.get(f"/api/jobs/{job_id}/candidates").json()
    every = client.get(f"/api/jobs/{job_id}/candidates?hide_duplicates=false").json()
    assert shown["total"] == 1 and every["total"] == 2


def test_zip_upload(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("a.docx", docx_bytes(FAKE_CV_VI))
        zf.writestr(
            "b.docx", docx_bytes(FAKE_CV_VI.replace("an.nguyen", "khac").replace("0912", "0988"))
        )
        zf.writestr("readme.txt", "x")
    r = upload(client, job_id, [("cvs.zip", buf.getvalue(), "application/zip")])
    assert r.json()["zips"] == 1
    drain(db)
    assert client.get(f"/api/jobs/{job_id}/progress").json()["done"] == 2


def test_rejects_unsupported_type(client: Any) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    r = upload(client, job_id, [("virus.pdf", b"MZ\x90\x00" * 100, "application/pdf")])
    assert r.json()["accepted"] == 0 and r.json()["rejected"][0]["code"] == "unsupported_type"


def test_insufficient_credits(client: Any, db: Session) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    company = db.scalar(select(Company))
    assert company is not None
    company.credit_balance = 1
    db.commit()
    r = upload(
        client,
        job_id,
        [
            ("a.docx", docx_bytes("a" * 300), DOCX_MIME),
            ("b.docx", docx_bytes("b" * 300), DOCX_MIME),
        ],
    )
    assert r.status_code == 402
    assert db.scalar(select(func.count()).select_from(CvFile)) == 0


def test_upload_requires_criteria(client: Any) -> None:
    register(client, "a@example.com")
    job_id = client.post("/api/jobs", json={"title": "x"}).json()["id"]
    r = upload(client, job_id, [("a.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_criteria"


# ------------------------------------------------------------------ failures and credits


def test_provider_outage_retries_then_fails_without_charge(
    client: Any, db: Session, fake_ai: dict[str, Any]
) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    fake_ai["fail"] = PipelineError("llm_unavailable", file_fault=False, retryable=True)
    upload(client, job_id, [("a.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    for _ in range(3):
        db.execute(Task.__table__.update().values(run_after=func.now()))
        db.commit()
        run_one(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None and cv.status == "failed" and cv.error_code == "llm_unavailable"
    assert client.get("/api/me").json()["credit_balance"] == 50
    p = client.get(f"/api/jobs/{job_id}/progress").json()
    assert p["failures"][0]["message"]

    fake_ai["fail"] = None
    assert client.post(f"/api/jobs/{job_id}/retry-failed").json()["count"] == 1
    drain(db)
    assert client.get("/api/me").json()["credit_balance"] == 49


def test_charge_is_idempotent(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    upload(client, job_id, [("a.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    drain(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None
    from app.modules.credits import charge_cv

    assert charge_cv(db, cv.company_id, cv.id)
    db.commit()
    charges = db.scalar(
        select(func.count()).select_from(CreditLedger).where(CreditLedger.reason == "cv_processed")
    )
    assert charges == 1 and client.get("/api/me").json()["credit_balance"] == 49


def test_rescore_after_criteria_change(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    upload(client, job_id, [("a.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    drain(db)
    client.put(f"/api/jobs/{job_id}/criteria", json={"criteria": CRITERIA[:2], "hard_filters": {}})
    item = client.get(f"/api/jobs/{job_id}/candidates").json()["items"][0]
    assert item["stale_score"] is True
    assert client.post(f"/api/jobs/{job_id}/rescore").json()["count"] == 1
    drain(db)
    item = client.get(f"/api/jobs/{job_id}/candidates").json()["items"][0]
    assert item["stale_score"] is False
    assert client.get("/api/me").json()["credit_balance"] == 49  # not charged twice


def test_suggest_criteria(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = client.post("/api/jobs", json={"title": "KT", "jd_text": "Cần kế toán thuế"}).json()[
        "id"
    ]
    r = client.post(f"/api/jobs/{job_id}/criteria/suggest")
    assert r.status_code == 202 and r.json()["criteria_status"] == "suggesting"
    drain(db)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["criteria_status"] == "idle" and len(job["criteria"]) == 3
    assert job["hard_filters"]["min_years_experience"] == 2


# ------------------------------------------------------------------ tenant isolation


def test_tenant_isolation(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    upload(client, job_id, [("a.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)])
    drain(db)
    cand_id = client.get(f"/api/jobs/{job_id}/candidates").json()["items"][0]["id"]

    other = make_client()
    register(other, "b@example.com", company="Cty B")
    for path in (
        f"/api/jobs/{job_id}",
        f"/api/jobs/{job_id}/candidates",
        f"/api/jobs/{job_id}/progress",
        f"/api/jobs/{job_id}/export.xlsx",
        f"/api/candidates/{cand_id}",
        f"/api/candidates/{cand_id}/file",
    ):
        assert other.get(path).status_code == 404, path
    assert other.patch(f"/api/candidates/{cand_id}", json={"status": "rejected"}).status_code == 404
    assert (
        other.put(
            f"/api/jobs/{job_id}/criteria", json={"criteria": CRITERIA, "hard_filters": {}}
        ).status_code
        == 404
    )
    assert upload(other, job_id, [("x.docx", docx_bytes(FAKE_CV_VI), DOCX_MIME)]).status_code == 404
    r = other.post(
        f"/api/jobs/{job_id}/candidates/bulk-status", json={"ids": [cand_id], "status": "rejected"}
    )
    assert r.status_code == 404
    assert other.get("/api/jobs").json() == []
    assert client.get(f"/api/candidates/{cand_id}").json()["status"] == "new"


def test_unknown_ids_404(client: Any) -> None:
    register(client, "a@example.com")
    assert client.get(f"/api/jobs/{uuid.uuid4()}").status_code == 404
    assert client.get(f"/api/candidates/{uuid.uuid4()}").status_code == 404


def test_unzip_task_respects_credits(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    company = db.scalar(select(Company))
    assert company is not None
    company.credit_balance = 1
    db.commit()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("a.docx", docx_bytes(FAKE_CV_VI))
        zf.writestr("b.docx", docx_bytes(FAKE_CV_VI + "x"))
    upload(client, job_id, [("cvs.zip", buf.getvalue(), "application/zip")])
    drain(db)
    p = client.get(f"/api/jobs/{job_id}/progress").json()
    assert p["done"] == 1 and p["no_credit"] == 1


def test_jobs_module_has_no_unscoped_lookup() -> None:
    import inspect

    assert "company_id" in inspect.getsource(jobs_module.get_job)


def test_corrupt_file_is_charged_once(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    broken = b"%PDF-1.4\n" + b"\x00garbage" * 200
    upload(client, job_id, [("broken.pdf", broken, "application/pdf")])
    drain(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None and cv.status == "failed" and cv.error_code == "corrupt_file"
    assert client.get("/api/me").json()["credit_balance"] == 49
    assert client.post(f"/api/jobs/{job_id}/retry-failed").json()["count"] == 0


def _png_bytes() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (800, 1100), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_image_cv_goes_through_vision_ocr(
    client: Any, db: Session, fake_ai: dict[str, Any]
) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    upload(client, job_id, [("photo.png", _png_bytes(), "image/png")])
    drain(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None and cv.status == "done" and cv.extract_method == "ocr"
    assert fake_ai["ocr_pages"] == [1]
    # The OCR text is redacted before scoring.
    assert "0912 345 678" not in fake_ai["sent"][-1]


def test_doc_file_is_not_charged(client: Any, db: Session, fake_ai: dict[str, Any]) -> None:
    register(client, "a@example.com")
    job_id = make_job(client)
    doc = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 2000
    upload(client, job_id, [("old.doc", doc, "application/msword")])
    drain(db)
    cv = db.scalar(select(CvFile))
    assert cv is not None and cv.status == "failed" and cv.error_code == "doc_unsupported"
    assert client.get("/api/me").json()["credit_balance"] == 50
