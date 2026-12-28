"""AI client logic with litellm mocked (no network)."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import client as ai
from app.ai.schemas import CriteriaSuggestion
from app.errors import PipelineError
from app.models import AiCall, Company

GOOD = '{"criteria":[{"id":"tax","name":"Thuế","kind":"must","weight":5}],"hard_filters":{}}'


def _resp(content: str) -> SimpleNamespace:
    usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=200, prompt_cache_hit_tokens=400)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))], usage=usage
    )


@pytest.fixture
def ctx(db: Session) -> ai.CallContext:
    company = Company(name="x")
    db.add(company)
    db.flush()
    return ai.CallContext(db=db, company_id=company.id, ref_id=uuid.uuid4(), purpose="criteria")


def test_disables_deepseek_thinking_and_requests_json(
    monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext
) -> None:
    seen: dict[str, Any] = {}

    def fake(**kw: Any) -> SimpleNamespace:
        seen.update(kw)
        return _resp(GOOD)

    monkeypatch.setattr(ai.litellm, "completion", fake)
    out, model = ai.complete_json(ctx, "sys", "user", CriteriaSuggestion)
    assert out.criteria[0].id == "tax" and model == "deepseek/deepseek-flash"
    assert seen["extra_body"] == {"thinking": {"type": "disabled"}}
    assert seen["response_format"] == {"type": "json_object"}
    assert seen["messages"][0]["role"] == "system"  # static prompt first for prefix caching
    call = ctx.db.scalar(select(AiCall))
    assert call is not None and call.cached_tokens == 400 and float(call.cost_usd) > 0


def test_retries_once_on_invalid_json(monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext) -> None:
    replies = iter(["not json", GOOD])
    calls: list[list[dict[str, str]]] = []

    def fake(**kw: Any) -> SimpleNamespace:
        calls.append(kw["messages"])
        return _resp(next(replies))

    monkeypatch.setattr(ai.litellm, "completion", fake)
    ai.complete_json(ctx, "sys", "user", CriteriaSuggestion)
    assert len(calls) == 2 and "invalid" in calls[1][-1]["content"]


def test_bad_output_twice_raises(monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext) -> None:
    monkeypatch.setattr(ai.litellm, "completion", lambda **kw: _resp("{}"))
    with pytest.raises(PipelineError) as e:
        ai.complete_json(ctx, "sys", "user", CriteriaSuggestion)
    assert e.value.code == "llm_bad_output" and not e.value.file_fault


def test_falls_back_on_provider_error(monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext) -> None:
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "llm_fallback_model", "anthropic/claude-haiku-5-5")
    used: list[str] = []

    def fake(**kw: Any) -> SimpleNamespace:
        used.append(kw["model"])
        if kw["model"].startswith("deepseek/"):
            raise TimeoutError("boom")
        return _resp(GOOD)

    monkeypatch.setattr(ai.litellm, "completion", fake)
    _, model = ai.complete_json(ctx, "sys", "user", CriteriaSuggestion)
    assert model == "anthropic/claude-haiku-5-5" and used[0].startswith("deepseek/")


def test_peak_hours() -> None:
    assert ai.is_deepseek_peak(datetime(2026, 12, 28, 2, 0, tzinfo=UTC))  # Monday 09:00 VN
    assert not ai.is_deepseek_peak(datetime(2026, 12, 28, 5, 0, tzinfo=UTC))
    assert not ai.is_deepseek_peak(datetime(2026, 12, 27, 2, 0, tzinfo=UTC))  # Sunday


def test_router_gateway(monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext) -> None:
    from pydantic import SecretStr

    from app.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "llm_model", "openai/deepseek")
    monkeypatch.setattr(s, "llm_api_base", "https://router.example/v1")
    monkeypatch.setattr(s, "llm_api_key", SecretStr("k"))
    seen: dict[str, Any] = {}

    def fake(**kw: Any) -> SimpleNamespace:
        seen.update(kw)
        return _resp(GOOD)

    monkeypatch.setattr(ai.litellm, "completion", fake)
    ai.complete_json(ctx, "sys", "user", CriteriaSuggestion)
    assert seen["api_base"] == "https://router.example/v1" and seen["api_key"] == "k"
    assert seen["extra_body"] == {"thinking": {"type": "disabled"}}


def test_ocr_images_falls_back_to_second_model(
    monkeypatch: pytest.MonkeyPatch, ctx: ai.CallContext
) -> None:
    from app.config import get_settings

    monkeypatch.setattr(
        get_settings(),
        "ocr_models",
        ["openai/kr/claude-haiku-5.5", "openai/dp/zai-org/glm-5.3-flash"],
    )
    used: list[str] = []

    def fake(**kw: Any) -> SimpleNamespace:
        used.append(kw["model"])
        assert kw["messages"][0]["content"][1]["type"] == "image_url"
        assert "response_format" not in kw
        if "haiku" in kw["model"]:
            raise TimeoutError("slow")
        return _resp("Nguyễn Văn A\nKế toán")

    monkeypatch.setattr(ai.litellm, "completion", fake)
    text = ai.ocr_images(ctx, [b"\xff\xd8\xff fake"])
    assert text.startswith("Nguyễn") and len(used) == 2
    calls = list(ctx.db.scalars(select(AiCall).where(AiCall.kind == "ocr")))
    assert [c.ok for c in calls] == [False, True] and calls[1].pages == 1
