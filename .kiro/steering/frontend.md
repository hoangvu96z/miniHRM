---
inclusion: fileMatch
fileMatchPattern: ["frontend/**"]
---
# Frontend conventions

- React + TypeScript strict mode. No `any` without a comment explaining why.
- Server data only through TanStack Query hooks in `src/api/`. No fetch calls inside components.
- API types mirror backend Pydantic schemas; keep them in `src/api/types.ts` (or generated from OpenAPI).
- UI text in Vietnamese, kept in one strings file so English can be added later. Code and identifiers in English.
- Users are non-technical: plain labels, no jargon, show what will happen before it costs credits (e.g. "Sẽ trừ 120 credit"), clear error messages with a next step.
- Every async action has loading, empty and error states. Long processing shows progress, not a spinner only.
- Display times in Asia/Ho_Chi_Minh; numbers and money in vi-VN format.
- Never put candidate PII in URLs, localStorage or analytics events.
- Use shadcn/ui components before writing custom ones. Must work on a 1366×768 laptop screen.
