"""M2: get text out of a CV file. Embedded text first, OCR when quality is too low."""

import io
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import docx
import pypdfium2 as pdfium
from PIL import Image, ImageOps, UnidentifiedImageError

from app.ai.client import CallContext, ocr_file, ocr_images
from app.config import get_settings
from app.errors import PipelineError
from app.modules import ingest

MAX_PAGES = 20
MIN_CHARS_PER_PAGE = 200
MAX_CHARS = 30_000

# Characters valid in Vietnamese that live in the Latin-1 Supplement block.
_VALID_LATIN1 = set("àáâãèéêìíòóôõùúýÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝ")
_WS = re.compile(r"[ \t\u00a0]+")
# pdfium is not thread-safe; the worker runs several threads, so all pdfium calls share one lock.
PDFIUM_LOCK = threading.Lock()


@dataclass
class Extracted:
    text: str
    pages: int
    method: str  # pdf_text | docx_text | ocr | ocr_layout


def mojibake_ratio(text: str) -> float:
    """Share of letters that look like TCVN3/VNI legacy-font garbage or invalid characters."""
    letters = 0
    bad = 0
    for ch in text:
        if ch.isspace():
            continue
        letters += 1
        code = ord(ch)
        if ch == "\ufffd" or (code < 32) or 0xA0 <= code <= 0xFF and ch not in _VALID_LATIN1:
            bad += 1
    return bad / letters if letters else 1.0


_TOKEN = re.compile(r"[^\W\d_]+")


def glued_ratio(text: str) -> float:
    """Share of words that look like several words stuck together ("professionalwith")."""
    words = [w for w in _TOKEN.findall(text) if len(w) >= 3]
    if not words:
        return 0.0
    return sum(1 for w in words if len(w) >= 18) / len(words)


def text_quality_ok(text: str, pages: int) -> bool:
    stripped = text.strip()
    if len(stripped) < MIN_CHARS_PER_PAGE * max(pages, 1) * 0.5:
        return False
    return mojibake_ratio(stripped) < 0.03 and glued_ratio(stripped) < 0.02


def clean(text: str) -> str:
    lines = [_WS.sub(" ", ln).strip() for ln in text.splitlines()]
    out: list[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip()[:MAX_CHARS]


def _pdf_text(path: Path) -> tuple[str, int]:
    with PDFIUM_LOCK:
        return _pdf_text_unlocked(path)


def _pdf_text_unlocked(path: Path) -> tuple[str, int]:
    try:
        pdf = pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as exc:
        msg = str(exc).lower()
        if "password" in msg:
            raise PipelineError("encrypted_pdf", file_fault=True) from exc
        raise PipelineError("corrupt_file", file_fault=True) from exc
    try:
        n = len(pdf)
        if n > MAX_PAGES:
            raise PipelineError("too_many_pages", file_fault=True)
        parts = []
        for i in range(n):
            page = pdf[i]
            parts.append(page.get_textpage().get_text_bounded())
        return "\n\n".join(parts), n
    finally:
        pdf.close()


def _docx_text(path: Path) -> str:
    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise PipelineError("corrupt_file", file_fault=True) from exc
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            seen: list[str] = []
            for cell in row.cells:
                if cell.text not in seen:  # merged cells repeat
                    seen.append(cell.text)
            parts.append(" | ".join(seen))
    return "\n".join(parts)


def extract(ctx: CallContext, path: Path, filename: str, mime: str) -> Extracted:
    if mime == ingest.PDF:
        text, pages = _pdf_text(path)
        if text_quality_ok(text, pages):
            return Extracted(clean(text), pages, "pdf_text")
        return _ocr(ctx, path, filename, mime, pages)
    if mime == ingest.DOCX:
        text = _docx_text(path)
        if text_quality_ok(text, 1):
            return Extracted(clean(text), 1, "docx_text")
        return _ocr(ctx, path, filename, mime, 1)
    if mime in (ingest.JPEG, ingest.PNG, ingest.WEBP):
        return _ocr(ctx, path, filename, mime, 1)
    if mime == ingest.DOC:
        if get_settings().ocr_provider == "deepseek_api":
            return _ocr(ctx, path, filename, mime, 1)
        # Vision models cannot read .doc; not the candidate's fault, so not charged.
        raise PipelineError("doc_unsupported", file_fault=False)
    raise PipelineError("unsupported_type", file_fault=True)


def _to_jpeg(img: Image.Image) -> bytes:
    max_px = get_settings().ocr_image_max_px
    img = ImageOps.exif_transpose(img)  # phone photos carry rotation in EXIF
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.thumbnail((max_px, max_px))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def page_images(path: Path, mime: str) -> list[bytes]:
    """Render a PDF or image file to JPEG page images for vision OCR."""
    max_pages = get_settings().ocr_max_pages
    if mime == ingest.PDF:
        with PDFIUM_LOCK:
            try:
                pdf = pdfium.PdfDocument(str(path))
            except pdfium.PdfiumError as exc:
                raise PipelineError("corrupt_file", file_fault=True) from exc
            try:
                imgs = []
                for i in range(min(len(pdf), max_pages)):
                    page = pdf[i]
                    scale = get_settings().ocr_image_max_px / max(page.get_size())
                    imgs.append(page.render(scale=max(scale, 1.0)).to_pil())
            finally:
                pdf.close()
        return [_to_jpeg(i) for i in imgs]
    try:
        with Image.open(path) as im:
            im.load()
            return [_to_jpeg(im)]
    except (UnidentifiedImageError, OSError) as exc:
        raise PipelineError("corrupt_file", file_fault=True) from exc


_OCR_TAGS = re.compile(r"<｜/?(ref|box|det)｜>|\[\[[\d,\s]+\]\]")


def _ocr(ctx: CallContext, path: Path, filename: str, mime: str, pages: int) -> Extracted:
    if get_settings().ocr_provider == "vision_llm":
        images = page_images(path, mime)
        raw = ocr_images(ctx, images)
        n = len(images)
    else:
        page_texts = ocr_file(ctx, path, filename, mime)
        raw = "\n\n".join(page_texts)
        n = len(page_texts)
    text = clean(_OCR_TAGS.sub("", raw))
    if len(text) < 50:
        raise PipelineError("empty_text", file_fault=True)
    return Extracted(text, max(pages, n), "ocr")
