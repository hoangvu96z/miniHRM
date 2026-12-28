import os
import secrets
import tempfile
from collections.abc import Iterator
from pathlib import Path

from cryptography.fernet import Fernet

_TMP = Path(tempfile.mkdtemp(prefix="minihrm-test-"))
os.environ.update(
    {
        "DATABASE_URL": "postgresql+psycopg://hoangvu96z@localhost:5432/minihrm_test",
        "DATA_DIR": str(_TMP),
        "PII_KEY": Fernet.generate_key().decode(),
        "PII_HMAC_KEY": secrets.token_urlsafe(32),
        "DEEPSEEK_API_KEY": "",
        "MISTRAL_API_KEY": "",
        "LLM_FALLBACK_MODEL": "",
        # Pin AI settings so a developer's .env never changes test behavior.
        "LLM_MODEL": "deepseek/deepseek-flash",
        "LLM_API_BASE": "",
        "LLM_API_KEY": "",
    }
)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.db import get_engine, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402

HEADERS = {"X-Requested-With": "minihrm"}


@pytest.fixture(scope="session", autouse=True)
def _migrate() -> None:
    cfg = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).parent.parent / "alembic"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "heads")


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    yield
    with get_engine().begin() as conn:
        tables = (
            conn.execute(
                text(
                    "select tablename from pg_tables "
                    "where schemaname='public' and tablename<>'alembic_version'"
                )
            )
            .scalars()
            .all()
        )
        conn.execute(text("TRUNCATE " + ", ".join(tables) + " CASCADE"))


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sessionmaker()() as s:
        yield s


def make_client() -> TestClient:
    c = TestClient(app)
    c.headers.update(HEADERS)
    return c


@pytest.fixture
def client() -> TestClient:
    return make_client()


def register(c: TestClient, email: str, company: str = "Cty A") -> dict[str, object]:
    r = c.post(
        "/api/auth/register",
        json={"company_name": company, "email": email, "password": "matkhau123", "full_name": "HR"},
    )
    assert r.status_code == 201, r.text
    return r.json()
