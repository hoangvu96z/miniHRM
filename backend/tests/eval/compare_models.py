"""Compare vision LLMs on OCR + parse/score for the 10 fake CVs. Calls paid APIs through the router.

    PYTHONPATH=. uv run --with pillow python -m tests.eval.compare_models

Writes images to tests/eval/out/ and a report to ../docs/eval-ocr-models.md.
"""

import base64
import json
import statistics
import time
import unicodedata
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import litellm

from app.ai.schemas import Criterion, HardFilters, ParseScoreOutput
from app.config import get_settings
from app.modules import hard_filter, parse_score, redact
from tests.eval.fake_cvs import CRITERIA, CVS, HARD_FILTERS, FakeCv, render, truth_text

litellm.suppress_debug_info = True
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

MODELS = {
    "Haiku 5.5": ("openai/kr/claude-haiku-5.5", 0.10, 0.50),
    "GLM-5.3-Flash": ("openai/dp/zai-org/glm-5.3-flash", 0.15, 0.50),
}
OCR_PROMPT = (
    "Transcribe all text in this CV image exactly, keeping Vietnamese diacritics. "
    "If there are columns, read each column fully (left column first). Plain text only, no commentary."
)
OUT = Path(__file__).parent / "out"


@dataclass
class Result:
    cv: str
    model: str
    ocr_recall: float = 0.0
    ocr_s: float = 0.0
    score_s: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    reasoning: int = 0
    cost: float = 0.0
    json_ok: bool = False
    total: float | None = None
    years: float | None = None
    passed: bool | None = None
    evidence_ok: str = ""
    lang: str = ""
    error: str = ""


def _norm_words(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", s).lower()
    for ch in "•*#|/()–—-,.:;":
        s = s.replace(ch, " ")
    return s.split()


def recall(truth: str, got: str) -> float:
    t, g = Counter(_norm_words(truth)), Counter(_norm_words(got))
    return sum(min(c, g[w]) for w, c in t.items()) / max(sum(t.values()), 1)


def _call(model: str, messages: list[dict[str, object]], **kw: object):  # type: ignore[no-untyped-def]
    s = get_settings()
    return litellm.completion(
        model=model,
        api_base=s.llm_api_base,
        api_key=s.llm_api_key.get_secret_value(),
        messages=messages,
        max_tokens=8000,
        timeout=240,
        **kw,
    )


def _usage(r, res: Result, price_in: float, price_out: float) -> None:  # type: ignore[no-untyped-def]
    u = r.usage
    res.tokens_in += u.prompt_tokens
    res.tokens_out += u.completion_tokens
    res.reasoning += int(
        getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
    )
    res.cost += (u.prompt_tokens * price_in + u.completion_tokens * price_out) / 1e6


def run_one(cv: FakeCv, label: str) -> Result:
    model, p_in, p_out = MODELS[label]
    res = Result(cv=cv.key, model=label)
    img = base64.b64encode((OUT / f"{cv.key}.jpg").read_bytes()).decode()
    try:
        t = time.time()
        r = _call(
            model,
            [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": OCR_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/jpeg;base64," + img},
                        },
                    ],
                }
            ],
        )
        res.ocr_s = time.time() - t
        _usage(r, res, p_in, p_out)
        text = r.choices[0].message.content or ""
        (OUT / f"{cv.key}.{label.replace(' ', '_')}.txt").write_text(text, encoding="utf-8")
        res.ocr_recall = recall(truth_text(cv), text)

        red = redact.redact(text).text
        crit = [Criterion.model_validate(c) for c in CRITERIA]
        t = time.time()
        r = _call(
            model,
            [
                {"role": "system", "content": parse_score.build_system_prompt(crit)},
                {"role": "user", "content": "CV:\n" + red},
            ],
            response_format={"type": "json_object"},
        )
        res.score_s = time.time() - t
        _usage(r, res, p_in, p_out)
        raw = (r.choices[0].message.content or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")[raw.find("{") :]
        out = ParseScoreOutput.model_validate(json.loads(raw))
        res.json_ok = True
        bd, res.total = parse_score.finalize(crit, out, red)
        res.evidence_ok = (
            f"{sum(1 for b in bd if b['evidence_verified'])}/{sum(1 for b in bd if b['evidence'])}"
        )
        res.years = out.profile.total_years_experience
        res.lang = out.profile.cv_language
        res.passed, _ = hard_filter.evaluate(HardFilters.model_validate(HARD_FILTERS), out.profile)
    except Exception as exc:
        res.error = f"{type(exc).__name__}: {str(exc)[:120]}"
    return res


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for cv in CVS:
        render(cv, str(OUT / f"{cv.key}.jpg"))
    jobs = [(cv, label) for cv in CVS for label in MODELS]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda a: run_one(*a), jobs))
    by_cv = {cv.key: cv for cv in CVS}

    lines = [
        "# So sánh OCR + chấm điểm: Haiku 5.5 và GLM-5.3-Flash",
        "",
        "10 CV giả (5 tiếng Việt, 5 tiếng Anh), render thành ảnh. Gọi qua 9router. "
        "Chi phí ước tính theo giá niêm yết (Haiku 5.5: $0.10/$0.50, GLM-5.3-Flash: $0.15/$0.50 mỗi 1M token).",
        "",
        "## Từng CV",
        "",
        "| CV | Kỳ vọng | Model | OCR đúng | Điểm | Năm KN (thật) | Lọc cứng (kỳ vọng) | Bằng chứng khớp | Thời gian | Chi phí |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        cv = by_cv[r.cv]
        if r.error:
            lines.append(
                f"| {r.cv} | {cv.expected} | {r.model} | {r.ocr_recall:.0%} | LỖI: {r.error} | | | | | |"
            )
            continue
        lines.append(
            f"| {r.cv} | {cv.expected} | {r.model} | {r.ocr_recall:.1%} | {r.total:.0f} | "
            f"{r.years} ({cv.expected_years}) | {'Đạt' if r.passed else 'Không'} "
            f"({'Đạt' if cv.expected_pass else 'Không'}) | {r.evidence_ok} | "
            f"{r.ocr_s + r.score_s:.1f}s | ${r.cost:.5f} |"
        )
    lines += [
        "",
        "## Tổng hợp",
        "",
        "| Model | OCR đúng (TB) | JSON hợp lệ | Lọc cứng đúng | Năm KN lệch ≤1 | TB điểm mạnh / vừa / yếu | Thời gian TB | Token suy nghĩ | Chi phí / CV |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label in MODELS:
        rs = [r for r in results if r.model == label]
        ok = [r for r in rs if r.json_ok]

        def avg(level: str, ok: list[Result] = ok) -> str:
            v = [r.total for r in ok if by_cv[r.cv].expected == level and r.total is not None]
            return f"{statistics.mean(v):.0f}" if v else "—"

        filt = sum(1 for r in ok if r.passed == by_cv[r.cv].expected_pass)
        yrs = sum(
            1 for r in ok if r.years is not None and abs(r.years - by_cv[r.cv].expected_years) <= 1
        )
        lines.append(
            f"| {label} | {statistics.mean(r.ocr_recall for r in rs):.1%} | {len(ok)}/{len(rs)} | {filt}/{len(ok)} | "
            f"{yrs}/{len(ok)} | {avg('strong')} / {avg('medium')} / {avg('weak')} | "
            f"{statistics.mean(r.ocr_s + r.score_s for r in rs):.1f}s | {sum(r.reasoning for r in rs)} | "
            f"${statistics.mean(r.cost for r in rs):.5f} |"
        )
    report = Path(__file__).parents[3] / "docs" / "eval-ocr-models.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
