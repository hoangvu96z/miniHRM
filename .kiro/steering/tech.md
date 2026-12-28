---
inclusion: always
---
# Tech stack and commands

Architecture details (API list, DB tables, screens): `docs/ARCHITECTURE.md`. Read it before adding endpoints, tables or screens.

## Stack
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (sync or async, pick one and keep it), Alembic.
- Queue: `tasks` table in Postgres with `FOR UPDATE SKIP LOCKED`. Do not add Redis/Celery without asking.
- AI: cloud APIs only, called through LiteLLM. LLM goes through the user's 9router gateway (`LLM_API_BASE`, OpenAI-compatible) with model `openai/deepseek` (router combo "deepseek", served by DeepSeek V4.1 Flash). OCR (`OCR_PROVIDER=vision_llm`, default) sends JPEG page images (rendered with pypdfium2 + Pillow, max 5 pages, 1600 px) to vision models through the same router: `openai/kr/claude-haiku-5.5`, fallback `openai/dp/zai-org/glm-5.3-flash`. `OCR_PROVIDER=deepseek_api` switches to the DeepSeek OCR API (needed for legacy .doc). Never put router keys in code or logs.
- File reading: PyMuPDF, python-docx, LibreOffice headless for .doc, pillow-heif.
- DB: PostgreSQL 16. pgvector only from phase 2.
- Frontend: React + Vite + TypeScript, Tailwind, shadcn/ui, TanStack Query and Table.
- Deploy: docker compose (caddy, api, worker, postgres) on a VPS in Vietnam.

## Local environment (macOS)
- Python is managed by `uv`. Never use the system `python3` (3.9). Run tools through `uv run ...`.
- Postgres 16 runs as a brew service. Postgres 14 is also installed on this machine, so call v16 binaries by full path: `/opt/homebrew/opt/postgresql@16/bin/psql`.
- Databases: `minihrm` (dev), `minihrm_test` (tests). Local user `hoangvu96z`, no password.
- No Docker on this machine yet. Do not assume `docker` exists.

## Commands (backend, run in `backend/`)
- Install: `uv sync`
- API: `uv run uvicorn app.main:app --reload --port 8000`
- Worker: `uv run python -m app.worker`
- Migrate: `uv run alembic upgrade head`; new migration: `uv run alembic revision --autogenerate -m "..."`
- Tests: `uv run pytest`
- Lint/format: `uv run ruff check . && uv run ruff format .`; types: `uv run mypy app`

## Commands (frontend, run in `frontend/`)
- `npm install`, `npm run dev` (proxies /api to :8000), `npm run build`, `npm run lint` (oxlint), `npm test` (vitest)

## Skills
- `.kiro/skills/fastapi`: official FastAPI skill (copied from the installed `fastapi` package). Re-copy after upgrading FastAPI: `cp -R backend/.venv/lib/python3.12/site-packages/fastapi/.agents/skills/fastapi .kiro/skills/`.
- `.kiro/skills/shadcn`: official shadcn/ui skill (`npx skills add shadcn/ui`). Use `npx shadcn@latest add <component>` from `frontend/`; never hand-write components that exist in the registry.

## Dependencies
Ask before adding a new runtime dependency. Prefer the standard library or what is already in the stack.
