import io
import zipfile

import pytest

from app.ai.schemas import Criterion, HardFilters, ParseScoreOutput, Profile
from app.errors import PayloadTooLarge
from app.modules import extract, hard_filter, ingest, parse_score, redact
from tests.helpers import CRITERIA, FAKE_CV_VI, docx_bytes, fake_parse_score, pdf_bytes


def test_redact_removes_pii() -> None:
    r = redact.redact(FAKE_CV_VI)
    assert r.name == "Nguyễn Văn An"
    assert r.email == "an.nguyen@example.com"
    assert r.phone == "0912 345 678"
    for leaked in (
        "Nguyễn Văn An",
        "an.nguyen@example.com",
        "0912 345 678",
        "Lê Lợi",
        "01/02/1995",
    ):
        assert leaked not in r.text
    assert (
        "[NAME]" in r.text and "[PHONE]" in r.text and "[ADDRESS]" in r.text and "[DOB]" in r.text
    )
    # Work dates and content survive redaction.
    assert "03/2019" in r.text and "MISA" in r.text


def test_redact_phone_formats() -> None:
    for phone in ("+84 912 345 678", "0912.345.678", "(+84) 912-345-678", "0283 8123 456"):
        assert redact.redact(f"Liên hệ: {phone}").phone is not None, phone


def test_redact_name_label_and_uppercase() -> None:
    r = redact.redact("CURRICULUM VITAE\nHọ và tên: Trần Thị Bình\nTRẦN THỊ BÌNH là kế toán")
    assert r.name == "Trần Thị Bình"
    assert "Bình" not in r.text and "BÌNH" not in r.text


def test_mojibake_detection() -> None:
    assert extract.mojibake_ratio("Kinh nghiệm làm việc tại công ty") < 0.03
    assert extract.mojibake_ratio("Kinh nghiÖm lµm viÖc t¹i c«ng ty") > 0.03


def test_text_quality_short_text_needs_ocr() -> None:
    assert not extract.text_quality_ok("abc", 1)
    assert extract.text_quality_ok(FAKE_CV_VI, 1)


def test_sniff_types(tmp_path) -> None:  # type: ignore[no-untyped-def]
    p = tmp_path / "a.docx"
    p.write_bytes(docx_bytes("hello"))
    assert ingest.sniff(p.read_bytes()[:16], p) == ingest.DOCX
    assert ingest.sniff(pdf_bytes(["x"])[:16]) == ingest.PDF
    assert ingest.sniff(b"\x89PNG\r\n\x1a\n" + b"0" * 8) == ingest.PNG
    assert ingest.sniff(b"MZ\x90\x00") is None


def test_pdf_and_docx_text_extraction(tmp_path) -> None:  # type: ignore[no-untyped-def]
    pdf = tmp_path / "cv.pdf"
    pdf.write_bytes(pdf_bytes(["Accountant at ABC Company 2019 - present"] * 20))
    text, pages = extract._pdf_text(pdf)
    assert pages == 1 and "Accountant" in text
    d = tmp_path / "cv.docx"
    d.write_bytes(docx_bytes(FAKE_CV_VI))
    assert "MISA" in extract._docx_text(d)


def test_unzip_rejects_traversal_and_junk(tmp_path) -> None:  # type: ignore[no-untyped-def]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../evil.pdf", pdf_bytes(["x"]))
        zf.writestr("/abs.pdf", pdf_bytes(["x"]))
        zf.writestr("__MACOSX/._a.pdf", b"junk")
        zf.writestr("notes.txt", b"hello")
        zf.writestr("cvs/good.pdf", pdf_bytes(["good"]))
    p = tmp_path / "a.zip"
    p.write_bytes(buf.getvalue())
    entries, skipped = ingest.unpack_zip(p)
    assert [e.name for e in entries] == ["good.pdf"]
    assert skipped == ["notes.txt"]


def test_unzip_entry_limit(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_zip_entries", 2)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for i in range(3):
            zf.writestr(f"{i}.pdf", pdf_bytes(["x"]))
    p = tmp_path / "a.zip"
    p.write_bytes(buf.getvalue())
    with pytest.raises(PayloadTooLarge):
        ingest.unpack_zip(p)


def test_finalize_caps_unverified_evidence_and_fills_missing() -> None:
    criteria = [Criterion.model_validate(c) for c in CRITERIA]
    out = fake_parse_score()
    out.scores = out.scores[:2] + [out.scores[2]]
    breakdown, total = parse_score.finalize(criteria, out, FAKE_CV_VI)
    by = {b["criterion_id"]: b for b in breakdown}
    assert by["tax"]["evidence_verified"] is True and by["tax"]["score"] == 9
    assert by["english"]["evidence_verified"] is False and by["english"]["score"] == 5
    # (9*5 + 8*3 + 5*2) / (10*10) * 100
    assert total == 79.0

    missing = ParseScoreOutput.model_validate({**out.model_dump(), "scores": []})
    breakdown, total = parse_score.finalize(criteria, missing, FAKE_CV_VI)
    assert total == 0 and all(b["reason"] == parse_score.NO_EVIDENCE for b in breakdown)


@pytest.mark.parametrize(
    ("filters", "profile", "passed"),
    [
        ({"min_years_experience": 3}, {"total_years_experience": 5}, True),
        ({"min_years_experience": 3}, {"total_years_experience": 1}, False),
        ({"min_years_experience": 3}, {"total_years_experience": None}, True),
        ({"locations": ["Hồ Chí Minh"]}, {"location": "Quận 1, TP HCM"}, True),
        ({"locations": ["Hà Nội"]}, {"location": "Sài Gòn"}, False),
        ({"min_degree": "bachelor"}, {"highest_degree": "college"}, False),
        ({"min_degree": "bachelor"}, {"highest_degree": "master"}, True),
    ],
)
def test_hard_filters(filters: dict, profile: dict, passed: bool) -> None:  # type: ignore[type-arg]
    ok, _ = hard_filter.evaluate(
        HardFilters.model_validate(filters), Profile.model_validate(profile)
    )
    assert ok is passed


def test_redact_keeps_city_only() -> None:
    r = redact.redact("Địa chỉ: 12 Lê Lợi, Quận 1, TP HCM\nAddress: 45 Nguyen Trai Street")
    assert "Địa chỉ: [ADDRESS], TP HCM" in r.text
    assert "Address: [ADDRESS]" in r.text and "Nguyen Trai" not in r.text


def test_profile_accepts_numeric_years() -> None:
    p = Profile.model_validate(
        {"education": [{"year": 2017}], "experiences": [{"start": 2019, "end": "present"}]}
    )
    assert p.education[0].year == "2017" and p.experiences[0].start == "2019"


def test_pdf_text_is_thread_safe(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from concurrent.futures import ThreadPoolExecutor

    paths = []
    for i in range(12):
        p = tmp_path / f"{i}.pdf"
        p.write_bytes(pdf_bytes([f"Line {i} " * 10] * 30))
        paths.append(p)
    with ThreadPoolExecutor(8) as ex:
        pages = list(ex.map(lambda p: extract._pdf_text(p)[1], paths * 4))
    assert pages == [1] * 48


def test_job_title_is_not_a_name() -> None:
    assert redact.guess_name("INFORMATION TECHNOLOGY TECHNICIAN I\nSummary\nIT support") is None
    assert (
        redact.guess_name("KẾ TOÁN TỔNG HỢP\nNguyễn Văn Bình\nEmail: b@example.com")
        == "Nguyễn Văn Bình"
    )


def test_glued_words_trigger_ocr() -> None:
    good = "Senior accountant with experience in tax filing and monthly closing. " * 10
    glued = "Senioraccountantwith experienceintaxfiling and monthlyclosingprocess. " * 10
    assert extract.text_quality_ok(good, 1)
    assert not extract.text_quality_ok(glued, 1)
    assert extract.glued_ratio("Kế toán tổng hợp, kê khai thuế GTGT hàng tháng") == 0


def test_page_images_pdf_and_exif_rotation(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import io

    from PIL import Image

    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(pdf_bytes(["hello"]))
    imgs = extract.page_images(pdf, ingest.PDF)
    assert len(imgs) == 1
    with Image.open(io.BytesIO(imgs[0])) as im:
        assert max(im.size) <= 1600 and im.format == "JPEG"

    # A landscape photo with EXIF orientation=6 (rotate 90) must come out portrait.
    photo = tmp_path / "p.jpg"
    img = Image.new("RGB", (1200, 800), "white")
    exif = Image.Exif()
    exif[0x0112] = 6
    img.save(photo, exif=exif)
    out = extract.page_images(photo, ingest.JPEG)
    with Image.open(io.BytesIO(out[0])) as im:
        assert im.size[1] > im.size[0]


def test_section_headings_are_not_names() -> None:
    for heading in (
        "Core Qualifications",
        "Career Overview",
        "Financial Management",
        "Professional Summary",
    ):
        assert redact.guess_name(f"{heading}\nAccountant with 5 years") is None, heading
