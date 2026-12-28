"""Full-flow evaluation on public CVs with real Vietnamese JDs. Calls paid APIs through the router.

    PYTHONPATH=. uv run --with pillow python -m tests.eval.full_flow

Inputs (gitignored, see tests/eval/out/):
- public/*.pdf     100 English resumes, CC0 (huggingface.co/datasets/opensporks/resumes)
- jds/{it,acc,mkt}.txt  real job ads from VietJobs (MIT, github.com/VinNLP/VietJobs)

Steps:
1. Translate 50 resumes to Vietnamese (localized, fake contact data added), cached in out/vi/.
2. Render 20 Vietnamese CVs and 10 English CVs to images (some photo-like) for the OCR path.
   The other CVs go through the text path (PDF text / DOCX), like the app.
3. For each model: suggest criteria from each JD, then for every CV: extract/OCR -> redact ->
   parse+score against its own-category JD and one other JD -> hard filters.
4. Write docs/eval-full-flow.md.
"""

import base64
import json
import random
import statistics
import threading
import time
import unicodedata
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import litellm
import pypdfium2 as pdfium
from pydantic import BaseModel, ValidationError

from app.ai import prompts
from app.ai.schemas import CriteriaSuggestion, ParseScoreOutput
from app.config import get_settings
from app.modules import extract, hard_filter, parse_score, redact
from tests.helpers import docx_bytes

litellm.suppress_debug_info = True
warnings.filterwarnings("ignore")

OUT = Path(__file__).parent / "out"
PUB, VI, IMG = OUT / "public", OUT / "vi", OUT / "img"
MODELS = {
    "Haiku 5.5": ("openai/kr/claude-haiku-5.5", 0.10, 0.50),
    "GLM-5.3-Flash": ("openai/dp/zai-org/glm-5.3-flash", 0.15, 0.50),
}
TRANSLATOR = "openai/deepseek"
CATS = {"it": "IT", "acc": "Kế toán", "mkt": "Marketing"}
OTHER = {"it": "acc", "acc": "mkt", "mkt": "it"}
OCR_PROMPT = (
    "Transcribe all text in these CV page images exactly, keeping Vietnamese diacritics. "
    "If there are columns, read each column fully (left column first). Plain text only, no commentary."
)
random.seed(7)
_lock = threading.Lock()


def call(
    model: str, messages: list[dict[str, Any]], json_mode: bool = False
) -> tuple[str, dict[str, float]]:
    s = get_settings()
    kw: dict[str, Any] = {"response_format": {"type": "json_object"}} if json_mode else {}
    if "deepseek" in model:
        kw["extra_body"] = {"thinking": {"type": "disabled"}}
    t = time.time()
    for attempt in range(3):
        try:
            r = litellm.completion(
                model=model,
                api_base=s.llm_api_base,
                api_key=s.llm_api_key.get_secret_value(),
                messages=messages,
                max_tokens=8000,
                timeout=240,
                **kw,
            )
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    u = r.usage
    reasoning = int(
        getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
    )
    return r.choices[0].message.content or "", {
        "in": u.prompt_tokens,
        "out": u.completion_tokens,
        "reasoning": reasoning,
        "s": time.time() - t,
    }


def call_json[T: BaseModel](
    model: str, system: str, user: str, schema: type[T]
) -> tuple[T, dict[str, float], int]:
    """Same policy as the app: one retry with the validation error appended. Returns (out, usage, tries)."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    total: dict[str, float] = defaultdict(float)
    for attempt in (1, 2):
        raw, u = call(model, messages, json_mode=True)
        for k, v in u.items():
            total[k] += v
        text = raw.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{") :]
        try:
            return schema.model_validate(json.loads(text)), dict(total), attempt
        except (json.JSONDecodeError, ValidationError) as exc:
            if attempt == 2:
                raise
            messages += [
                {"role": "assistant", "content": raw[:4000]},
                {
                    "role": "user",
                    "content": f"Your JSON was invalid: {str(exc)[:1500]}\nReturn the corrected JSON only.",
                },
            ]
    raise AssertionError


# ------------------------------------------------------------------ dataset


@dataclass
class Cv:
    key: str
    cat: str
    lang: str
    fmt: str  # pdf_text | docx_text | image | photo
    truth: str
    path: Path
    pages: list[Path] = field(default_factory=list)


class ViCv(BaseModel):
    name: str
    headline: str
    phone: str
    email: str
    city: str
    sections: list[dict[str, Any]]  # {"title": str, "lines": [str]}


TRANSLATE_PROMPT = """Convert this English resume into a realistic Vietnamese CV as written by a Vietnamese candidate in Ho Chi Minh City.
- Translate everything into natural Vietnamese. Keep tool/technology names (Excel, SAP, Java, Google Ads...) in English.
- Keep every fact (roles, dates, skills, degrees, achievements). Do not add or remove experience.
- Replace US company names with plausible Vietnamese company names and US universities with Vietnamese universities. Replace US cities with Vietnamese districts/cities.
- Invent a Vietnamese full name, a Vietnamese mobile number (09xx xxx xxx) and an email @example.com.
- Dates as MM/YYYY. Section titles in Vietnamese uppercase (MỤC TIÊU, KINH NGHIỆM LÀM VIỆC, HỌC VẤN, KỸ NĂNG, CHỨNG CHỈ...).
Return JSON: {"name":"","headline":"","phone":"","email":"","city":"","sections":[{"title":"","lines":[""]}]}"""


def vi_text(v: ViCv) -> str:
    lines = [v.name, v.headline, v.phone, v.email, v.city]
    for s in v.sections:
        lines.append(s["title"])
        lines += [str(x) for x in s.get("lines", [])]
    return "\n".join(lines)


def build_dataset() -> list[Cv]:
    pdfs = sorted(PUB.glob("*.pdf"))
    by_cat: dict[str, list[Path]] = defaultdict(list)
    for p in pdfs:
        by_cat[p.name.split("_")[0]].append(p)
    VI.mkdir(exist_ok=True)
    IMG.mkdir(exist_ok=True)
    cvs: list[Cv] = []
    to_translate: list[Path] = []
    for cat, files in by_cat.items():
        files = files[:]
        random.shuffle(files)
        half = len(files) // 2
        to_translate += files[:half]
        for i, p in enumerate(files[half:]):
            text, _ = extract._pdf_text(p)
            fmt = "image" if i < 3 else "pdf_text"  # 3-4 English CVs per category through OCR
            cvs.append(Cv(p.stem, cat, "en", fmt, text, p))

    def translate(p: Path) -> None:
        dst = VI / f"{p.stem}.json"
        if dst.exists():
            return
        text, _ = extract._pdf_text(p)
        try:
            v, _, _ = call_json(TRANSLATOR, TRANSLATE_PROMPT, text[:9000], ViCv)
        except Exception as exc:
            print(f"   translate failed {p.name}: {type(exc).__name__}", flush=True)
            return
        dst.write_text(v.model_dump_json(indent=1), encoding="utf-8")
        print(f"   translated {p.name}", flush=True)

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(translate, to_translate))

    counters: Counter[str] = Counter()
    for p in to_translate:
        cat = p.name.split("_")[0]
        if not (VI / f"{p.stem}.json").exists():
            continue
        v = ViCv.model_validate_json((VI / f"{p.stem}.json").read_text(encoding="utf-8"))
        n = counters[cat]
        counters[cat] += 1
        fmt = (
            ["photo", "image", "photo", "image", "image", "photo", "image"][n]
            if n < 7
            else "docx_text"
        )
        key = f"vi_{p.stem}"
        if fmt == "docx_text":
            dst = VI / f"{key}.docx"
            dst.write_bytes(docx_bytes(vi_text(v)))
            cvs.append(Cv(key, cat, "vi", fmt, vi_text(v), dst))
        else:
            cvs.append(Cv(key, cat, "vi", fmt, vi_text(v), VI / f"{p.stem}.json"))
    return cvs


# ------------------------------------------------------------------ rendering (Pillow)


def _render_vi(v: ViCv, layout: str, photo: bool, stem: str) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont

    reg = "/System/Library/Fonts/Supplemental/Arial.ttf"
    bold = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    W, H = 1240, 1754
    pages: list[Any] = []

    def new_page(sidebar: bool) -> Any:
        img = Image.new("RGB", (W, H), "white")
        if sidebar:
            ImageDraw.Draw(img).rectangle([0, 0, 420, H], fill=(226, 236, 248))
        pages.append(img)
        return ImageDraw.Draw(img)

    def wrap(d: Any, text: str, f: Any, width: int) -> list[str]:
        out, cur = [], ""
        for w in text.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) > width and cur:
                out.append(cur)
                cur = w
            else:
                cur = t
        return out + [cur]

    side = layout == "two_col"
    d = new_page(side)
    x0, width, y = (470, 720, 60) if side else (70, 1100, 60)
    if side:
        sy = 60
        for text, size, b in [
            (v.name, 36, True),
            (v.headline, 24, False),
            ("", 0, False),
            ("LIÊN HỆ", 26, True),
            (v.phone, 22, False),
            (v.email, 22, False),
            (v.city, 22, False),
        ]:
            if not text:
                sy += 20
                continue
            f = ImageFont.truetype(bold if b else reg, size)
            for ln in wrap(d, text, f, 340):
                d.text((40, sy), ln, font=f, fill="black")
                sy += size + 10
        skill = next((s for s in v.sections if "KỸ NĂNG" in s["title"].upper()), None)
        if skill:
            sy += 20
            d.text((40, sy), skill["title"], font=ImageFont.truetype(bold, 26), fill="black")
            sy += 40
            f = ImageFont.truetype(reg, 21)
            for item in skill.get("lines", []):
                for ln in wrap(d, "• " + str(item), f, 340):
                    if sy < H - 60:
                        d.text((40, sy), ln, font=f, fill="black")
                    sy += 30
        sections = [s for s in v.sections if s is not skill]
    else:
        if layout == "canva":
            d.rectangle([0, 0, W, 230], fill=(35, 65, 115))
            d.text((70, 50), v.name, font=ImageFont.truetype(bold, 46), fill="white")
            d.text((70, 120), v.headline, font=ImageFont.truetype(reg, 26), fill="white")
            d.text(
                (70, 165),
                f"{v.phone} · {v.email} · {v.city}",
                font=ImageFont.truetype(reg, 22),
                fill="white",
            )
            y = 280
        else:
            d.text((70, y), v.name, font=ImageFont.truetype(bold, 42), fill="black")
            y += 60
            d.text(
                (70, y),
                f"{v.headline} | {v.phone} | {v.email} | {v.city}",
                font=ImageFont.truetype(reg, 22),
                fill="black",
            )
            y += 50
        sections = v.sections
    for s in sections:
        items = [("h", s["title"])] + [("l", str(x)) for x in s.get("lines", [])]
        for kind, text in items:
            f = ImageFont.truetype(bold if kind == "h" else reg, 27 if kind == "h" else 22)
            for ln in wrap(d, text, f, width):
                if y > H - 80:
                    if len(pages) >= 3:
                        break
                    d = new_page(False)
                    x0, width, y = 70, 1100, 60
                d.text((x0, y), ln, font=f, fill="black")
                y += 40 if kind == "h" else 31
            if kind == "h":
                y += 4
        y += 14
    return _save(pages, photo, stem)


def _save(pages: list[Any], photo: bool, stem: str) -> list[Path]:
    from PIL import ImageFilter

    out = []
    for i, img in enumerate(pages):
        if photo:
            img = img.rotate(random.uniform(-2, 2), expand=True, fillcolor=(232, 230, 224))
            img = img.filter(ImageFilter.GaussianBlur(0.9)).resize((930, 1316)).convert("L")
            q = 60
        else:
            img = img.resize((1000, 1415))
            q = 80
        p = IMG / f"{stem}_p{i + 1}.jpg"
        img.save(p, quality=q)
        out.append(p)
    return out


def render_all(cvs: list[Cv]) -> None:
    layouts = ["two_col", "canva", "one_col"]
    for i, cv in enumerate(c for c in cvs if c.fmt in ("image", "photo")):
        if cv.lang == "vi":
            v = ViCv.model_validate_json(cv.path.read_text(encoding="utf-8"))
            cv.pages = _render_vi(v, layouts[i % 3], cv.fmt == "photo", cv.key)
        else:
            with extract.PDFIUM_LOCK:
                pdf = pdfium.PdfDocument(str(cv.path))
            with extract.PDFIUM_LOCK:
                imgs = [pdf[j].render(scale=1.6).to_pil() for j in range(min(len(pdf), 3))]
                pdf.close()
            cv.pages = _save(imgs, cv.fmt == "photo", cv.key)


# ------------------------------------------------------------------ evaluation


def _words(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", s).lower()
    for ch in "•*#|/()–—-,.:;":
        s = s.replace(ch, " ")
    return s.split()


def recall(truth: str, got: str) -> float:
    t, g = Counter(_words(truth)), Counter(_words(got))
    return sum(min(c, g[w]) for w, c in t.items()) / max(sum(t.values()), 1)


@dataclass
class Row:
    model: str
    cv: str
    cat: str
    lang: str
    fmt: str
    ocr_recall: float | None = None
    scores: dict[str, float] = field(default_factory=dict)  # jd -> total
    passed: dict[str, bool] = field(default_factory=dict)
    evidence: list[tuple[int, int]] = field(default_factory=list)
    retries: int = 0
    errors: list[str] = field(default_factory=list)
    tokens_in: float = 0
    tokens_out: float = 0
    reasoning: float = 0
    seconds: float = 0
    cost: float = 0


def run_cv(model_label: str, cv: Cv, criteria: dict[str, CriteriaSuggestion]) -> Row:
    model, p_in, p_out = MODELS[model_label]
    row = Row(model_label, cv.key, cv.cat, cv.lang, cv.fmt)

    def add(u: dict[str, float]) -> None:
        row.tokens_in += u["in"]
        row.tokens_out += u["out"]
        row.reasoning += u["reasoning"]
        row.seconds += u["s"]
        row.cost += (u["in"] * p_in + u["out"] * p_out) / 1e6

    try:
        if cv.pages:
            content: list[dict[str, Any]] = [{"type": "text", "text": OCR_PROMPT}]
            for p in cv.pages:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/jpeg;base64,"
                            + base64.b64encode(p.read_bytes()).decode()
                        },
                    }
                )
            text, u = call(model, [{"role": "user", "content": content}])
            add(u)
            row.ocr_recall = recall(cv.truth, text)
            (IMG / f"{cv.key}.{model_label.replace(' ', '_')}.txt").write_text(
                text, encoding="utf-8"
            )
            text = extract.clean(text)
        elif cv.fmt == "docx_text":
            text = extract.clean(extract._docx_text(cv.path))
        else:
            text = extract.clean(extract._pdf_text(cv.path)[0])
        red = redact.redact(text).text
        for jd in (cv.cat, OTHER[cv.cat]):
            sugg = criteria[jd]
            out, u, tries = call_json(
                model,
                parse_score.build_system_prompt(sugg.criteria),
                "CV:\n" + red,
                ParseScoreOutput,
            )
            add(u)
            row.retries += tries - 1
            bd, total = parse_score.finalize(sugg.criteria, out, red)
            row.scores[jd] = total
            row.passed[jd], _ = hard_filter.evaluate(sugg.hard_filters, out.profile)
            row.evidence.append(
                (sum(1 for b in bd if b["evidence_verified"]), sum(1 for b in bd if b["evidence"]))
            )
    except Exception as exc:
        row.errors.append(f"{type(exc).__name__}: {str(exc)[:100]}")
    with _lock:
        print(
            f"  {model_label:14} {cv.key:40} {cv.fmt:9} "
            f"own={row.scores.get(cv.cat, '—')} other={row.scores.get(OTHER[cv.cat], '—')} "
            f"{'ERR ' + row.errors[0] if row.errors else ''}",
            flush=True,
        )
    return row


def auc(pos: list[float], neg: list[float]) -> float:
    if not pos or not neg:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def report(
    cvs: list[Cv],
    rows: list[Row],
    crit: dict[str, dict[str, CriteriaSuggestion]],
    jds: dict[str, str],
) -> str:
    L = [
        "# Đánh giá đủ luồng: Haiku 5.5 và GLM-5.3-Flash",
        "",
        "Dữ liệu:",
        "- **JD thật** từ [VietJobs](https://github.com/VinNLP/VietJobs) (MIT): "
        + ", ".join(f"{CATS[k]}: *{jds[k].splitlines()[0]}*" for k in CATS)
        + ".",
        "- **CV công khai** từ [Resume Dataset](https://huggingface.co/datasets/opensporks/resumes) (CC0): "
        f"{sum(c.lang == 'en' for c in cvs)} CV tiếng Anh giữ nguyên, {sum(c.lang == 'vi' for c in cvs)} CV dịch sang "
        "tiếng Việt (đổi tên công ty/trường sang Việt Nam, thêm SĐT/email giả) bằng DeepSeek.",
        f"- Định dạng: PDF có chữ {sum(c.fmt == 'pdf_text' for c in cvs)}, DOCX {sum(c.fmt == 'docx_text' for c in cvs)}, "
        f"ảnh sạch {sum(c.fmt == 'image' for c in cvs)}, ảnh chụp nghiêng/mờ {sum(c.fmt == 'photo' for c in cvs)}. "
        "CV tiếng Việt dạng ảnh có 3 bố cục: 2 cột, Canva, 1 cột.",
        "- Mỗi CV chấm 2 lần: với JD đúng ngành và với 1 JD khác ngành. Tiêu chí do chính model đó gợi ý từ JD.",
        "- Chi phí ước tính theo giá niêm yết (Haiku 5.5 $0.10/$0.50, GLM-5.3-Flash $0.15/$0.50 mỗi 1M token).",
        "",
        "## Tổng hợp",
        "",
        "| | " + " | ".join(MODELS) + " |",
        "|---|" + "---|" * len(MODELS),
    ]

    def per(fn: Any) -> str:
        return " | ".join(fn([r for r in rows if r.model == m]) for m in MODELS)

    def mean(xs: list[float], fmt: str = "{:.0f}") -> str:
        return fmt.format(statistics.mean(xs)) if xs else "—"

    ok = lambda rs: [r for r in rs if not r.errors]  # noqa: E731
    lines = [
        ("Lỗi (sau khi gọi lại)", lambda rs: f"{sum(1 for r in rs if r.errors)}/{len(rs)} CV"),
        (
            "Phải gọi lại vì JSON sai",
            lambda rs: f"{sum(r.retries for r in rs)} lần / {2 * len(rs)} lần chấm",
        ),
        ("Điểm TB, JD đúng ngành", lambda rs: mean([r.scores[r.cat] for r in ok(rs)])),
        ("Điểm TB, JD khác ngành", lambda rs: mean([r.scores[OTHER[r.cat]] for r in ok(rs)])),
        (
            "Phân biệt đúng/khác ngành (AUC)",
            lambda rs: (
                f"{auc([r.scores[r.cat] for r in ok(rs)], [r.scores[OTHER[r.cat]] for r in ok(rs)]):.3f}"
            ),
        ),
        (
            "CV mà điểm đúng ngành > khác ngành",
            lambda rs: (
                f"{sum(r.scores[r.cat] > r.scores[OTHER[r.cat]] for r in ok(rs))}/{len(ok(rs))}"
            ),
        ),
        (
            "OCR đúng chữ TB, CV tiếng Việt",
            lambda rs: mean(
                [r.ocr_recall for r in rs if r.ocr_recall is not None and r.lang == "vi"], "{:.1%}"
            ),
        ),
        (
            "OCR đúng chữ TB, CV tiếng Anh",
            lambda rs: mean(
                [r.ocr_recall for r in rs if r.ocr_recall is not None and r.lang == "en"], "{:.1%}"
            ),
        ),
        (
            "OCR đúng chữ thấp nhất",
            lambda rs: mean([min(r.ocr_recall for r in rs if r.ocr_recall is not None)], "{:.1%}"),
        ),
        (
            "Bằng chứng khớp nguyên văn",
            lambda rs: (
                f"{sum(a for r in rs for a, _ in r.evidence) / max(sum(b for r in rs for _, b in r.evidence), 1):.1%}"
            ),
        ),
        (
            "Thời gian TB / CV (OCR + 2 lần chấm)",
            lambda rs: mean([r.seconds for r in rs], "{:.1f}s"),
        ),
        ("Token suy nghĩ TB / CV", lambda rs: mean([r.reasoning for r in rs])),
        ("Chi phí TB / CV (2 lần chấm)", lambda rs: mean([r.cost for r in rs], "${:.5f}")),
        (
            "Chi phí ước tính 1.000 CV (1 lần chấm)",
            lambda rs: mean([r.cost / 2 * 1000 for r in rs], "${:.2f}"),
        ),
    ]
    for name, fn in lines:
        L.append(f"| {name} | {per(fn)} |")

    L += [
        "",
        "## Theo ngôn ngữ và định dạng",
        "",
        "| Nhóm | Model | Số CV | Điểm đúng ngành | Điểm khác ngành | AUC | Lỗi |",
        "|---|---|---|---|---|---|---|",
    ]
    groups = [
        ("Tiếng Việt", lambda r: r.lang == "vi"),
        ("Tiếng Anh", lambda r: r.lang == "en"),
        ("Ảnh / ảnh chụp (OCR)", lambda r: r.fmt in ("image", "photo")),
        ("PDF / DOCX có chữ", lambda r: r.fmt in ("pdf_text", "docx_text")),
    ]
    for cat in CATS:
        groups.append((f"Ngành {CATS[cat]}", lambda r, c=cat: r.cat == c))
    for gname, pred in groups:
        for m in MODELS:
            rs = [r for r in rows if r.model == m and pred(r)]
            o = ok(rs)
            L.append(
                f"| {gname} | {m} | {len(rs)} | {mean([r.scores[r.cat] for r in o])} | "
                f"{mean([r.scores[OTHER[r.cat]] for r in o])} | "
                f"{auc([r.scores[r.cat] for r in o], [r.scores[OTHER[r.cat]] for r in o]):.3f} | "
                f"{sum(1 for r in rs if r.errors)} |"
            )

    L += ["", "## Hai model có xếp hạng giống nhau không", ""]
    for cat in CATS:
        a = {
            r.cv: r.scores.get(cat)
            for r in rows
            if r.model == "Haiku 5.5" and r.cat == cat and not r.errors
        }
        b = {
            r.cv: r.scores.get(cat)
            for r in rows
            if r.model == "GLM-5.3-Flash" and r.cat == cat and not r.errors
        }
        common = [k for k in a if k in b]
        if len(common) > 2:
            ra = {k: i for i, k in enumerate(sorted(common, key=lambda k: a[k]))}
            rb = {k: i for i, k in enumerate(sorted(common, key=lambda k: b[k]))}
            n = len(common)
            rho = 1 - 6 * sum((ra[k] - rb[k]) ** 2 for k in common) / (n * (n * n - 1))
            top_a = set(sorted(common, key=lambda k: -a[k])[:5])
            top_b = set(sorted(common, key=lambda k: -b[k])[:5])
            L.append(
                f"- {CATS[cat]}: tương quan thứ hạng Spearman = {rho:.2f}; top 5 trùng {len(top_a & top_b)}/5 CV."
            )

    L += ["", "## Tiêu chí model gợi ý từ JD", ""]
    for cat in CATS:
        L.append(f"**{CATS[cat]}** ({jds[cat].splitlines()[0]})")
        for m in MODELS:
            s = crit[m][cat]
            f = s.hard_filters
            L.append(
                f"- {m}: "
                + "; ".join(
                    f"{c.name} ({'bắt buộc' if c.kind == 'must' else 'ưu tiên'}, {c.weight})"
                    for c in s.criteria
                )
                + f". Lọc cứng: KN ≥ {f.min_years_experience}, khu vực {f.locations or '—'}, bằng {f.min_degree or '—'}."
            )
        L.append("")

    L += [
        "## Từng CV",
        "",
        "| CV | Ngành | Ngôn ngữ | Định dạng | "
        + " | ".join(f"{m}: đúng / khác / OCR" for m in MODELS)
        + " |",
        "|---|---|---|---|" + "---|" * len(MODELS),
    ]
    idx = {(r.model, r.cv): r for r in rows}
    for cv in sorted(cvs, key=lambda c: (c.cat, c.lang, c.key)):
        cells = []
        for m in MODELS:
            r = idx[(m, cv.key)]
            if r.errors:
                cells.append("LỖI")
                continue
            o = f"{r.ocr_recall:.0%}" if r.ocr_recall is not None else "—"
            cells.append(f"{r.scores[cv.cat]:.0f} / {r.scores[OTHER[cv.cat]]:.0f} / {o}")
        L.append(
            f"| {cv.key} | {CATS[cv.cat]} | {cv.lang} | {cv.fmt} | " + " | ".join(cells) + " |"
        )
    errs = [f"- {r.model} {r.cv}: {r.errors[0]}" for r in rows if r.errors]
    if errs:
        L += ["", "## Lỗi", ""] + errs
    return "\n".join(L) + "\n"


def main() -> None:
    jds = {k: (OUT / "jds" / f"{k}.txt").read_text(encoding="utf-8") for k in CATS}
    print("1/4 dataset + translation")
    cvs = build_dataset()
    print(f"   {len(cvs)} CVs:", Counter((c.lang, c.fmt) for c in cvs))
    print("2/4 rendering images")
    render_all(cvs)
    print("3/4 criteria from JDs")
    crit: dict[str, dict[str, CriteriaSuggestion]] = defaultdict(dict)
    for m, (model, _, _) in MODELS.items():
        for k, jd in jds.items():
            crit[m][k], _, _ = call_json(
                model, prompts.load(prompts.CRITERIA_VERSION), jd, CriteriaSuggestion
            )
    print("4/4 scoring")
    jobs = [(m, cv) for cv in cvs for m in MODELS]
    with ThreadPoolExecutor(10) as ex:
        rows = list(ex.map(lambda a: run_cv(a[0], a[1], crit[a[0]]), jobs))
    md = report(cvs, rows, crit, jds)
    (Path(__file__).parents[3] / "docs" / "eval-full-flow.md").write_text(md, encoding="utf-8")
    (OUT / "full_flow_rows.json").write_text(
        json.dumps([r.__dict__ for r in rows], ensure_ascii=False, default=str)
    )
    print(md)


if __name__ == "__main__":
    main()
