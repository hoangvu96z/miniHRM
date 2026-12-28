---
inclusion: always
---
# Working rules for this repo

- Talk to the user in Vietnamese. Docs in `docs/` in Vietnamese. Code, commits and steering in English.
- Build in small vertical slices that run end to end (API + worker + UI) instead of finishing one layer at a time.
- Definition of done for a change: lint, type check and tests pass; migration applied locally; `.env.example` and docs updated if config or behavior changed.
- Commit messages: Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`).
- Do not add features, modules or providers beyond the current task; propose them instead.
- Ask before: adding dependencies, destructive DB changes, changing the AI provider/model defaults, anything that sends data to a new third party.
