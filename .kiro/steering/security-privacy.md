---
inclusion: always
---
# Security and personal data rules (non-negotiable)

Vietnam's Personal Data Protection Law 91/2025/QH15 applies. Candidate CVs are personal data.

## Tenant isolation
- Every business table has `company_id`. Every query is scoped by the current user's `company_id`, including lookups by id. A missing scope is a bug, not a style issue.
- Return 404 (not 403) for objects of another company.
- Each new endpoint gets a test proving company A cannot read or change company B's data.

## PII
- Candidate name, email, phone, address, date of birth and photo never go to an LLM. Redact first (module `redact`), send placeholders like `[NAME]`, `[PHONE]`.
- Exception: scanned files and images go whole to the OCR API because text does not exist yet. Only the OCR step may receive raw files.
- Store name/email/phone encrypted (`*_enc` columns). Store `email_hash`/`phone_hash` (HMAC with a server key, normalized input) for duplicate detection.
- Never log CV text, PII, prompts containing CV content, or raw LLM responses. Log ids, counts, timings and error types.
- Original files live under `/data/cv/{company_id}/{sha256}`, never in a public directory; serve them only through an authenticated endpoint.

## Secrets and input
- Secrets only via environment variables (`.env` locally, never committed). Keep `.env.example` updated with names, not values.
- Uploads: check type by magic bytes, cap file size and ZIP total size, reject ZIP entries with absolute paths or `..`, limit file count per ZIP (zip bomb protection).
- Passwords hashed with argon2. Session cookies httpOnly, Secure, SameSite=Lax. CSRF protection on state-changing requests.
- Use ORM/parameterized queries only. No string-built SQL.
