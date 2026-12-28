"""Password hashing, session tokens and PII encryption/hashing."""

import hashlib
import hmac
import re
import secrets
import unicodedata
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet

from app.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def new_session_token() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


@lru_cache
def _fernet() -> Fernet:
    key = get_settings().pii_key.get_secret_value()
    if not key:
        raise RuntimeError("PII_KEY is not set")
    return Fernet(key.encode())


def encrypt(value: str | None) -> bytes | None:
    if not value:
        return None
    return _fernet().encrypt(value.encode())


def decrypt(value: bytes | None) -> str | None:
    if value is None:
        return None
    return _fernet().decrypt(value).decode()


def _hmac(value: str) -> bytes:
    key = get_settings().pii_hmac_key.get_secret_value()
    if not key:
        raise RuntimeError("PII_HMAC_KEY is not set")
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).digest()


def normalize_email(email: str) -> str:
    return unicodedata.normalize("NFKC", email).strip().lower()


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:]
    return digits


def email_hash(email: str | None) -> bytes | None:
    return _hmac("e:" + normalize_email(email)) if email else None


def phone_hash(phone: str | None) -> bytes | None:
    if not phone:
        return None
    norm = normalize_phone(phone)
    return _hmac("p:" + norm) if norm else None
