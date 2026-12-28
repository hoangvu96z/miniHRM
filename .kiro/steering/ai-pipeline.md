---
inclusion: fileMatch
fileMatchPattern: ["backend/app/ai/**", "backend/app/modules/**", "backend/app/worker.py"]
---
# Rules for AI calls and the CV pipeline

Pipeline per CV: ingest → extract (text or OCR) → redact → parse_score (one LLM call) → dedupe → save.

## Calling models
- All LLM calls go through `app/ai/` (LiteLLM). Model names come from config, never hard-coded in modules.
- DeepSeek Flash defaults to thinking mode. Always disable it for parse/score/criteria calls.
- Always request JSON output and validate it with the Pydantic schema. On invalid JSON: retry once with the validation error appended, then mark the CV failed with a clear reason. Do not silently accept partial data.
- Put the static part first (system prompt + JD criteria) and the CV last, so the prefix cache hits across a batch.
- Set timeouts and max output tokens on every call. Retry transient errors (429, 5xx, timeout) with backoff, max 3 attempts, then switch to the fallback model.
- Record every OCR/LLM call in `ai_calls` (provider, model, tokens, pages, cost_usd, latency, ok). Cost per CV must be measurable.
- DeepSeek peak hours (01–04 and 06–10 UTC, Mon–Fri) cost 2x. Non-urgent batches may be scheduled off-peak via `tasks.run_after`.

## OCR
- Read embedded text first (PyMuPDF / python-docx). Use OCR only when text quality fails: too few chars per page, high ratio of invalid characters, TCVN3/VNI mojibake, or broken 2-column reading order.
- OCR uses vision LLMs via `ocr_images` (default) or the DeepSeek OCR API via `ocr_file`. Both share a 15-slot semaphore. Apply EXIF rotation before sending photos.
- Embedded PDF text is also rejected when many words are glued together (`glued_ratio`), a common export bug.

## Scoring output
- Every criterion score includes a short quote from the CV as evidence. If no evidence exists, score 0 and say "không tìm thấy trong CV". The model must not invent facts.
- Output keys in English; skill names normalized to English; `summary` and reasons in the HR's UI language (default Vietnamese). Keep `cv_language`.
- Hard filters run on the parsed JSON in code, not in the prompt.

## Credits
- Deduct 1 credit when a CV finishes processing (success or a final failure caused by the file). Do not charge for our own errors (provider outage, bug). Check balance before enqueueing.
- Credit changes are rows in `credit_ledger`, written in the same transaction as the status change.

## Prompts
- Prompts live in `app/ai/prompts/` as versioned files. Changing a prompt or model = bump its version and run the evaluation set (`backend/tests/eval/`) before merging.
