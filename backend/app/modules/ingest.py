"""M1: receive files, detect type by magic bytes, store on disk, unpack ZIPs safely."""

import hashlib
import shutil
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO

from app.config import get_settings
from app.errors import PayloadTooLarge

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOC = "application/msword"
JPEG = "image/jpeg"
PNG = "image/png"
WEBP = "image/webp"
ZIP = "application/zip"

CV_TYPES = {PDF, DOCX, DOC, JPEG, PNG, WEBP}
_CHUNK = 1024 * 1024


def sniff(head: bytes, path: Path | None = None) -> str | None:
    """Detect file type from content. Returns a mime type or None if unsupported."""
    if head.startswith(b"%PDF"):
        return PDF
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return DOC
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return WEBP
    if head.startswith(b"PK\x03\x04"):
        if path is not None:
            try:
                with zipfile.ZipFile(path) as zf:
                    if "word/document.xml" in zf.namelist():
                        return DOCX
            except zipfile.BadZipFile:
                return None
        return ZIP
    return None


@dataclass
class StoredFile:
    path: Path
    sha256: str
    size: int
    mime: str | None


def _storage_dir(company_id: uuid.UUID) -> Path:
    d = get_settings().data_dir / "cv" / str(company_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _tmp_dir() -> Path:
    d = get_settings().data_dir / "tmp"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_stream(stream: IO[bytes], max_bytes: int) -> StoredFile:
    """Copy a stream to a temp file with a size cap, hashing as we go."""
    digest = hashlib.sha256()
    size = 0
    fd, tmp_name = tempfile.mkstemp(dir=_tmp_dir())
    tmp = Path(tmp_name)
    try:
        with open(fd, "wb") as out:
            while chunk := stream.read(_CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise PayloadTooLarge()
                digest.update(chunk)
                out.write(chunk)
        with tmp.open("rb") as fh:
            head = fh.read(16)
        return StoredFile(path=tmp, sha256=digest.hexdigest(), size=size, mime=sniff(head, tmp))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def commit_to_storage(company_id: uuid.UUID, stored: StoredFile) -> Path:
    """Move a temp file to its content-addressed location."""
    target = _storage_dir(company_id) / stored.sha256
    if target.exists():
        stored.path.unlink(missing_ok=True)
    else:
        shutil.move(stored.path, target)
    return target


def stash_zip(company_id: uuid.UUID, stored: StoredFile) -> Path:
    d = get_settings().data_dir / "zips" / str(company_id)
    d.mkdir(parents=True, exist_ok=True)
    target = d / f"{stored.sha256}.zip"
    shutil.move(stored.path, target)
    return target


def _safe_member_name(name: str) -> str | None:
    p = PurePosixPath(name.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts or name.endswith("/"):
        return None
    if any(part.startswith(".") or part == "__MACOSX" for part in p.parts):
        return None
    return p.name or None


@dataclass
class ZipEntry:
    name: str
    stored: StoredFile


def unpack_zip(path: Path) -> tuple[list[ZipEntry], list[str]]:
    """Extract CV files from a ZIP with zip-bomb protection.

    Returns (entries, skipped names). Nested ZIPs are skipped.
    """
    s = get_settings()
    max_file = s.max_file_mb * _CHUNK
    budget = s.max_zip_uncompressed_mb * _CHUNK
    entries: list[ZipEntry] = []
    skipped: list[str] = []
    with zipfile.ZipFile(path) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > s.max_zip_entries:
            raise PayloadTooLarge(f"File ZIP có quá {s.max_zip_entries} file.")
        for info in infos:
            name = _safe_member_name(info.filename)
            if name is None:
                continue
            if info.file_size > max_file:
                skipped.append(name)
                continue
            with zf.open(info) as member:
                try:
                    stored = save_stream(member, min(max_file, budget))
                except PayloadTooLarge:
                    skipped.append(name)
                    continue
            budget -= stored.size
            if budget <= 0:
                stored.path.unlink(missing_ok=True)
                raise PayloadTooLarge("Dung lượng giải nén của ZIP quá lớn.")
            if stored.mime not in CV_TYPES:
                stored.path.unlink(missing_ok=True)
                skipped.append(name)
                continue
            entries.append(ZipEntry(name=name, stored=stored))
    return entries, skipped
