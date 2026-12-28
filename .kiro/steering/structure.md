---
inclusion: always
---
# Project structure

```
backend/app/
  main.py          FastAPI app, router registration
  config.py        settings from env (pydantic-settings); the only place that reads os.environ
  db.py, models.py SQLAlchemy engine/session and ORM models
  api/             HTTP routers only: auth, jobs, candidates, credits. Thin: validate, call a module, return
  modules/         business logic, one package per module: ingest, extract, redact, parse_score, dedupe, export, credits
  ai/              LiteLLM client, prompts, output schemas, cost logging to ai_calls
  worker.py        task loop
backend/alembic/   migrations
backend/tests/     mirrors app/ layout; fixtures/cv/ holds sample CVs
frontend/src/      pages/, components/, api/ (typed client), lib/
deploy/            docker-compose.yml, Caddyfile
docs/              PLAN.md, ARCHITECTURE.md
```

Rules:
- Routers never call LiteLLM or the DB directly for business logic; they go through `modules/`.
- Modules do not import from `api/`. `ai/` does not import from `modules/`.
- Each module exposes a small public function with typed input/output (Pydantic models), so it can be tested alone and its model swapped without touching other modules.
- Module numbers M1–M16 in docs/PLAN.md map to these packages; keep names consistent with the docs.
