# Hợp đồng cho agent làm phân hệ (đọc trước khi code)

You own ONLY these paths for your feature `<name>`:
- `backend/app/features/<name>/` (models.py, service.py, api.py, tasks.py, jobs.py, schemas as needed)
- `backend/tests/features/test_<name>.py`
- `frontend/src/features/<name>/` (index.tsx exporting `feature: FeatureDef`, pages, api.ts)
- one Alembic migration file (see below)

Never edit any other file. In particular do NOT edit: `backend/app/models.py`, `backend/app/main.py`,
`backend/app/worker.py`, `backend/app/api/*`, `backend/app/config.py`, `backend/pyproject.toml`,
`frontend/src/router.tsx`, `frontend/src/pages/*`, `frontend/src/components/*`, `frontend/package.json`,
`frontend/src/index.css`, other features' folders. If you think you need to, stop and report it instead.
No new dependencies.

## Backend building blocks
- Models: `from app.db import Base`; copy the column helpers pattern from `app/models.py`
  (UUID pk `server_default=text("gen_random_uuid()")`, `company_id` FK to companies with index, timestamptz).
  Table names prefixed with your feature, e.g. `payroll_runs`. Reference employees via `ForeignKey("employees.id")`.
- Auth deps: `from app.api.deps import DbDep, UserDep, HrDep, ManagerDep, LimitDep, OffsetDep`.
  `user.company_id`, `user.role`, `user.employee_id` (None for owners without employee record).
  Raise `app.errors.NotFound / DomainError / Forbidden / Conflict` (Vietnamese messages).
- Employees: `from app.features.employees.service import get_employee, list_employees, phone_of`.
- Notifications: `from app.features.notifications.service import notify`
  `notify(db, company_id, channel="email"|"zalo"|"inapp", body=..., subject=..., recipient=..., employee_id=..., dedupe_key=...)`.
  Use a dedupe_key for reminders so they are sent once.
- Daily jobs: in `jobs.py`: `from app.registry import daily` then `@daily("<name>_<what>") def f(db, company_id): ...`.
- Background tasks: in `tasks.py`: `from app.registry import task`; enqueue with `app.modules.tasks.enqueue(db, company_id, "<type>", payload)`.
- LLM: `from app.ai.client import CallContext, complete_json` -> `complete_json(ctx, system, user, PydanticSchema)` returns `(obj, model)`.
  `ctx = CallContext(db=db, company_id=..., ref_id=None, purpose="<name>")`. Vision OCR: `from app.ai.client import ocr_images`.
  Run long LLM work in a task, not in the request, unless it is a single short call (< 15 s) the user waits for.
  Never send employee names/phones/IDs to the LLM except image OCR. Use `app.modules.redact.redact` for free text.
- Files: store under `get_settings().data_dir / "<name>" / str(company_id)`; detect type with `app.modules.ingest.sniff`.
- Money: use `decimal.Decimal`, round to whole VND with ROUND_HALF_UP. Dates: Asia/Ho_Chi_Minh.

## Migration
- `cd backend && uv run alembic revision --autogenerate -m "<name>"` AFTER your models exist.
  Then edit the new file: set `down_revision = "5823fcefcd64"` and keep ONLY operations for your own tables
  (autogenerate may pick up other agents' tables if they exist; delete those). Name every FK/constraint explicitly.
  Do not run `alembic upgrade` on the dev DB; the integrator merges heads. Tests create tables themselves (below).

## Tests
- `backend/tests/features/test_<name>.py` using fixtures from `tests/conftest.py` (`client`, `db`, `register`, `make_client`).
- The test DB is migrated by conftest with Alembic `upgrade heads`. Required: happy path, permissions (employee vs hr),
  tenant isolation (other company gets 404), at least one bad input. Mock LLM calls by monkeypatching the name
  imported in your service (e.g. `monkeypatch.setattr("app.features.<name>.service.complete_json", fake)`).
- Run only your tests: `cd backend && uv run pytest tests/features/test_<name>.py -q`. Also `uv run ruff check app/features/<name> tests/features/test_<name>.py` and `uv run mypy app/features/<name>`.

## Frontend building blocks
- `frontend/src/features/<name>/index.tsx`: `export const feature: FeatureDef = { id, group, nav: [{to, label, icon, minRole, order}], routes: [{path, element}] }`
  groups: recruit | people | time | grow | insight | admin. `minRole`: "employee" for self-service pages, default "hr".
- HTTP: `import { http } from "@/api/http"` (adds CSRF header). React Query hooks in `src/features/<name>/api.ts`.
- UI: shadcn components in `@/components/ui/*` (alert, avatar, badge, breadcrumb, button, card, checkbox, dialog, dropdown-menu,
  empty, field, input, label, progress, select, separator, sheet, sidebar, skeleton, sonner, spinner, table, tabs, textarea,
  toggle-group, tooltip). Layout helpers: `@/components/PageHeader` (PageHeader), `@/components/Panel` (Panel).
  Format: `@/lib/format` (formatDate, formatDateTime, formatVnd, formatNumber, initials). Current user: `useMe()` from `@/api/hooks` (`role`, `employee_id`).
  Employees picker data: `useEmployees()` from `@/features/employees/api`.
- Follow `.kiro/steering/frontend.md` and the shadcn skill rules: FieldGroup+Field forms, Empty for empty states, Skeleton, toast from "sonner",
  semantic colors only, `gap-*` not `space-*`, Vietnamese UI text, loading/empty/error states.
- Check: `cd frontend && npx tsc -b` must pass. Do not run `npm install`.

## Done = all of
1. Your backend tests pass, ruff + mypy clean on your paths.
2. `npx tsc -b` passes.
3. A short report: what you built, endpoints, tables, anything you could not do and why.
