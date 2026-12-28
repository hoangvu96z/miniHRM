---
inclusion: fileMatch
fileMatchPattern: ["backend/**/*.py", "backend/pyproject.toml"]
---
# Backend conventions

- Python 3.12, full type hints, `mypy` clean. Pydantic models for every request/response body and every module boundary.
- Code, identifiers and comments in English. User-facing messages (errors shown in UI) in Vietnamese, defined in one place so they can be translated later.
- Errors: raise domain exceptions in modules; map them to HTTP responses in one exception handler. API error shape: `{"error": {"code": "...", "message": "..."}}`.
- Long work (OCR, LLM, ZIP unpacking) never runs in the request. The API writes a `tasks` row and returns; the worker does the work.
- Worker tasks must be idempotent: re-running a task after a crash must not double-charge credits or duplicate candidates.
- Use UTC `timestamptz` everywhere; convert to Asia/Ho_Chi_Minh only for display/export.
- Pagination on every list endpoint (`limit` max 200, cursor or offset).

## Tests
- pytest against the real `minihrm_test` Postgres database, not SQLite.
- Never call real AI APIs in unit tests; mock at the `app/ai/` boundary. Real-API checks live in `tests/eval/` and run manually.
- Required for each feature: happy path, tenant isolation, and at least one bad-input case.
- Sample CVs in `tests/fixtures/cv/` must be fake or fully anonymized. Never commit real candidate CVs.
