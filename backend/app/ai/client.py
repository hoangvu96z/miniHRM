"""All LLM and OCR calls. Records usage and cost in ai_calls.

Modules call `complete_json` and `ocr_file`; tests mock these two functions.
"""

import base64
import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeVar

import httpx
import litellm
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import PipelineError
from app.models import AiCall

log = logging.getLogger(__name__)
litellm.suppress_debug_info = True

T = TypeVar("T", bound=BaseModel)

_ocr_slots = threading.BoundedSemaphore(get_settings().ocr_max_concurrency)

_TRANSIENT_STATUS = {408, 409, 429, 500, 502, 503, 504}


@dataclass
class CallContext:
    db: Session
    company_id: uuid.UUID
    ref_id: uuid.UUID | None
    purpose: str


def is_deepseek_peak(now: datetime | None = None) -> bool:
    """DeepSeek peak: 01:00-04:00 and 06:00-10:00 UTC, Monday to Friday."""
    now = now or datetime.now(UTC)
    if now.weekday() >= 5:
        return False
    return 1 <= now.hour < 4 or 6 <= now.hour < 10


def _llm_cost(model: str, input_tokens: int, cached: int, output: int) -> float:
    s = get_settings()
    price = s.llm_prices.get(model)
    if price is None:
        return 0.0
    uncached = max(input_tokens - cached, 0)
    cost = (uncached * price.input + cached * price.cached_input + output * price.output) / 1e6
    if model.startswith("deepseek/") and is_deepseek_peak():
        cost *= s.deepseek_peak_multiplier
    return cost


def _record(ctx: CallContext, **fields: Any) -> None:
    ctx.db.add(AiCall(company_id=ctx.company_id, ref_id=ctx.ref_id, purpose=ctx.purpose, **fields))
    ctx.db.flush()


def _provider(model: str) -> str:
    return model.split("/", 1)[0] if "/" in model else "unknown"


def _llm_kwargs(model: str) -> dict[str, Any]:
    s = get_settings()
    kwargs: dict[str, Any] = {
        "timeout": s.llm_timeout_s,
        "max_tokens": s.llm_max_output_tokens,
        "response_format": {"type": "json_object"},
    }
    if s.llm_api_base and model.startswith("openai/"):
        kwargs["api_base"] = s.llm_api_base
        kwargs["api_key"] = s.llm_api_key.get_secret_value() or None
    elif model.startswith("deepseek/"):
        kwargs["api_key"] = s.deepseek_api_key.get_secret_value() or None
        kwargs["api_base"] = s.deepseek_base_url
    if "deepseek" in model:
        # DeepSeek defaults to thinking mode; disable it to keep output tokens low.
        kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
    return kwargs


def _call_llm_once(ctx: CallContext, model: str, messages: list[dict[str, str]]) -> str:
    started = time.monotonic()
    try:
        resp = litellm.completion(model=model, messages=messages, **_llm_kwargs(model))
    except Exception as exc:
        _record(
            ctx,
            kind="llm",
            provider=_provider(model),
            model=model,
            latency_ms=int((time.monotonic() - started) * 1000),
            ok=False,
            error_type=type(exc).__name__,
        )
        status = getattr(exc, "status_code", None)
        transient = status in _TRANSIENT_STATUS or isinstance(exc, (TimeoutError, httpx.HTTPError))
        raise PipelineError("llm_unavailable", file_fault=False, retryable=transient) from exc

    usage = getattr(resp, "usage", None)
    input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    cached = int(getattr(usage, "prompt_cache_hit_tokens", 0) or 0)
    if not cached:
        details = getattr(usage, "prompt_tokens_details", None)
        cached = int(getattr(details, "cached_tokens", 0) or 0)
    _record(
        ctx,
        kind="llm",
        provider=_provider(model),
        model=model,
        input_tokens=input_tokens,
        cached_tokens=cached,
        output_tokens=output_tokens,
        cost_usd=_llm_cost(model, input_tokens, cached, output_tokens),
        latency_ms=int((time.monotonic() - started) * 1000),
        ok=True,
    )
    content = resp.choices[0].message.content
    return str(content or "")


def _parse[T: BaseModel](raw: str, schema: type[T]) -> T:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") :]
    return schema.model_validate(json.loads(text))


def complete_json[T: BaseModel](
    ctx: CallContext, system: str, user: str, schema: type[T]
) -> tuple[T, str]:
    """Call the primary model, validate JSON, retry once with the error, then try the fallback.

    Returns (parsed output, model name). Raises PipelineError.
    """
    s = get_settings()
    models = [s.llm_model] + ([s.llm_fallback_model] if s.llm_fallback_model else [])
    last_error: PipelineError | None = None
    for model in models:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for attempt in range(2):
            try:
                raw = _call_llm_once(ctx, model, messages)
            except PipelineError as exc:
                last_error = exc
                break  # provider error: move to fallback model
            try:
                return _parse(raw, schema), model
            except (json.JSONDecodeError, ValidationError) as exc:
                log.warning(
                    "invalid LLM JSON model=%s attempt=%d err=%s", model, attempt, type(exc)
                )
                last_error = PipelineError("llm_bad_output", file_fault=False)
                messages = messages + [
                    {"role": "assistant", "content": raw[:4000]},
                    {
                        "role": "user",
                        "content": "Your JSON was invalid: "
                        + str(exc)[:1500]
                        + "\nReturn the corrected JSON only.",
                    },
                ]
    assert last_error is not None
    raise last_error


# ---------------------------------------------------------------- OCR

OCR_PROMPT = (
    "Transcribe all text in these CV page images exactly, keeping Vietnamese diacritics and the "
    "original language. If there are columns, read each column fully (left column first). "
    "Plain text only, no commentary, no markdown."
)


def ocr_images(ctx: CallContext, images: list[bytes]) -> str:
    """Read JPEG page images with a vision model through the gateway. Tries ocr_models in order."""
    s = get_settings()
    content: list[dict[str, Any]] = [{"type": "text", "text": OCR_PROMPT}]
    for img in images:
        url = "data:image/jpeg;base64," + base64.b64encode(img).decode()
        content.append({"type": "image_url", "image_url": {"url": url}})
    last: PipelineError | None = None
    for model in s.ocr_models:
        kwargs = _llm_kwargs(model)
        kwargs.pop("response_format", None)
        kwargs["timeout"] = s.ocr_timeout_s
        kwargs["max_tokens"] = max(s.llm_max_output_tokens, 6000)
        started = time.monotonic()
        try:
            with _ocr_slots:
                resp = litellm.completion(
                    model=model, messages=[{"role": "user", "content": content}], **kwargs
                )
        except Exception as exc:
            _record(
                ctx,
                kind="ocr",
                provider=_provider(model),
                model=model,
                ok=False,
                error_type=type(exc).__name__,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            status = getattr(exc, "status_code", None)
            last = PipelineError(
                "ocr_unavailable",
                file_fault=False,
                retryable=status in _TRANSIENT_STATUS or status is None,
            )
            continue
        usage = getattr(resp, "usage", None)
        tin = int(getattr(usage, "prompt_tokens", 0) or 0)
        tout = int(getattr(usage, "completion_tokens", 0) or 0)
        _record(
            ctx,
            kind="ocr",
            provider=_provider(model),
            model=model,
            input_tokens=tin,
            output_tokens=tout,
            pages=len(images),
            cost_usd=_llm_cost(model, tin, 0, tout),
            latency_ms=int((time.monotonic() - started) * 1000),
            ok=True,
        )
        return str(resp.choices[0].message.content or "")
    assert last is not None
    raise last


def _ocr_deepseek(path: Path, filename: str, layout: bool) -> tuple[list[str], int]:
    s = get_settings()
    key = s.deepseek_api_key.get_secret_value()
    if not key:
        raise PipelineError("ocr_unavailable", file_fault=False)
    purpose = "rich_layout_recognition" if layout else "text_recognition"
    with path.open("rb") as fh:
        resp = httpx.post(
            f"{s.deepseek_base_url}/v1/tools/ocr",
            headers={"Authorization": f"Bearer {key}"},
            data={"purpose": purpose},
            files={"file": (filename, fh)},
            timeout=s.ocr_timeout_s,
        )
    if resp.status_code == 400:
        raise PipelineError("corrupt_file", file_fault=True)
    if resp.status_code != 200:
        raise PipelineError(
            "ocr_unavailable", file_fault=False, retryable=resp.status_code in _TRANSIENT_STATUS
        )
    body = resp.json()
    if "error" in body:
        msg = str(body["error"].get("message", "")).lower()
        if "password" in msg:
            raise PipelineError("encrypted_pdf", file_fault=True)
        if "format" in msg or "parse" in msg or "decode" in msg:
            raise PipelineError("corrupt_file", file_fault=True)
        raise PipelineError("ocr_unavailable", file_fault=False, retryable=True)
    pages = [str(p.get("text", "")) for p in body.get("pages", [])]
    return pages, int(body.get("page_count", len(pages)))


def _ocr_mistral(path: Path, mime: str) -> tuple[list[str], int]:
    s = get_settings()
    key = s.mistral_api_key.get_secret_value()
    if not key:
        raise PipelineError("ocr_unavailable", file_fault=False)
    data_url = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()
    if mime.startswith("image/"):
        document = {"type": "image_url", "image_url": data_url}
    else:
        document = {"type": "document_url", "document_url": data_url}
    resp = httpx.post(
        "https://api.mistral.ai/v1/ocr",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": "mistral-ocr-latest", "document": document},
        timeout=s.ocr_timeout_s,
    )
    if resp.status_code != 200:
        raise PipelineError(
            "ocr_unavailable", file_fault=False, retryable=resp.status_code in _TRANSIENT_STATUS
        )
    pages = [str(p.get("markdown", "")) for p in resp.json().get("pages", [])]
    return pages, len(pages)


def ocr_file(
    ctx: CallContext, path: Path, filename: str, mime: str, *, layout: bool = False
) -> list[str]:
    """OCR a file. DeepSeek first, Mistral as fallback. Returns text per page."""
    s = get_settings()
    providers: list[tuple[str, str, float]] = [
        ("deepseek", "deepseek-ocr", s.deepseek_ocr_usd_per_page)
    ]
    if s.mistral_api_key.get_secret_value():
        providers.append(("mistral", "mistral-ocr-latest", s.mistral_ocr_usd_per_page))
    last: PipelineError | None = None
    for provider, model, per_page in providers:
        started = time.monotonic()
        try:
            with _ocr_slots:
                if provider == "deepseek":
                    pages, count = _ocr_deepseek(path, filename, layout)
                else:
                    pages, count = _ocr_mistral(path, mime)
        except PipelineError as exc:
            _record(
                ctx,
                kind="ocr",
                provider=provider,
                model=model,
                ok=False,
                error_type=exc.code,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            if exc.file_fault:
                raise
            last = exc
            continue
        except httpx.HTTPError as exc:
            _record(
                ctx,
                kind="ocr",
                provider=provider,
                model=model,
                ok=False,
                error_type=type(exc).__name__,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            last = PipelineError("ocr_unavailable", file_fault=False, retryable=True)
            continue
        _record(
            ctx,
            kind="ocr",
            provider=provider,
            model=model,
            pages=count,
            cost_usd=count * per_page,
            latency_ms=int((time.monotonic() - started) * 1000),
            ok=True,
        )
        return pages
    assert last is not None
    raise last
