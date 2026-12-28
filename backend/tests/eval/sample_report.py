"""Summarize a random sample of CVs from tests/eval/out/full_flow_rows.json.

PYTHONPATH=. uv run python -m tests.eval.sample_report 50
"""

import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

from tests.eval.full_flow import CATS, MODELS, OTHER, OUT, auc


def main(n: int, seed: int = 42) -> str:
    rows = json.loads((OUT / "full_flow_rows.json").read_text())
    keys = sorted({r["cv"] for r in rows})
    pick = set(random.Random(seed).sample(keys, n))
    rows = [r for r in rows if r["cv"] in pick]
    first = {r["cv"]: r for r in rows}
    mix = Counter((r["lang"], r["fmt"]) for r in first.values())
    cats = Counter(r["cat"] for r in first.values())

    def mean(xs: list[float], f: str = "{:.0f}") -> str:
        return f.format(statistics.mean(xs)) if xs else "—"

    ok = lambda rs: [r for r in rs if not r["errors"]]  # noqa: E731
    own = lambda rs: [r["scores"][r["cat"]] for r in ok(rs)]  # noqa: E731
    oth = lambda rs: [r["scores"][OTHER[r["cat"]]] for r in ok(rs)]  # noqa: E731
    metrics = [
        ("Lỗi (sau khi gọi lại)", lambda rs: f"{sum(1 for r in rs if r['errors'])}/{len(rs)}"),
        (
            "Phải gọi lại vì JSON sai",
            lambda rs: f"{sum(r['retries'] for r in rs)} / {2 * len(rs)} lần chấm",
        ),
        ("Điểm TB, JD đúng ngành", lambda rs: mean(own(rs))),
        ("Điểm TB, JD khác ngành", lambda rs: mean(oth(rs))),
        (
            "Phân biệt đúng/khác ngành (AUC, 1.0 = hoàn hảo)",
            lambda rs: f"{auc(own(rs), oth(rs)):.3f}",
        ),
        (
            "CV có điểm đúng ngành > khác ngành",
            lambda rs: f"{sum(a > b for a, b in zip(own(rs), oth(rs), strict=True))}/{len(ok(rs))}",
        ),
        (
            "OCR đúng chữ TB, tiếng Việt",
            lambda rs: mean(
                [r["ocr_recall"] for r in rs if r["ocr_recall"] is not None and r["lang"] == "vi"],
                "{:.1%}",
            ),
        ),
        (
            "OCR đúng chữ TB, tiếng Anh",
            lambda rs: mean(
                [r["ocr_recall"] for r in rs if r["ocr_recall"] is not None and r["lang"] == "en"],
                "{:.1%}",
            ),
        ),
        (
            "OCR đúng chữ thấp nhất",
            lambda rs: mean(
                [min([r["ocr_recall"] for r in rs if r["ocr_recall"] is not None] or [0])], "{:.1%}"
            ),
        ),
        (
            "Bằng chứng khớp nguyên văn CV",
            lambda rs: (
                f"{sum(a for r in rs for a, _ in r['evidence']) / max(sum(b for r in rs for _, b in r['evidence']), 1):.1%}"
            ),
        ),
        (
            "Thời gian TB / CV (OCR nếu có + 2 lần chấm)",
            lambda rs: mean([r["seconds"] for r in rs], "{:.1f}s"),
        ),
        ("Token suy nghĩ TB / CV", lambda rs: mean([r["reasoning"] for r in rs])),
        (
            "Chi phí ước tính 1.000 CV (1 lần chấm, gồm OCR)",
            lambda rs: mean([r["cost"] / 2 * 1000 for r in rs], "${:.2f}"),
        ),
    ]
    L = [
        f"# Mẫu ngẫu nhiên {n}/{len(keys)} CV (seed {seed})",
        "",
        "Ngành: "
        + ", ".join(f"{CATS[k]} {v}" for k, v in cats.items())
        + ". Định dạng: "
        + ", ".join(f"{lang}/{fmt} {c}" for (lang, fmt), c in sorted(mix.items()))
        + ".",
        "",
        "| | " + " | ".join(MODELS) + " |",
        "|---|" + "---|" * len(MODELS),
    ]
    for name, fn in metrics:
        L.append(
            f"| {name} | "
            + " | ".join(fn([r for r in rows if r["model"] == m]) for m in MODELS)
            + " |"
        )
    L += [
        "",
        "| Nhóm | " + " | ".join(f"{m} đúng / khác ngành / AUC" for m in MODELS) + " |",
        "|---|" + "---|" * len(MODELS),
    ]
    groups = {
        "Tiếng Việt": lambda r: r["lang"] == "vi",
        "Tiếng Anh": lambda r: r["lang"] == "en",
        "Ảnh (OCR)": lambda r: r["fmt"] in ("image", "photo"),
        "Ảnh chụp mờ/nghiêng": lambda r: r["fmt"] == "photo",
        **{f"Ngành {v}": (lambda r, k=k: r["cat"] == k) for k, v in CATS.items()},
    }
    for g, pred in groups.items():
        cells = []
        for m in MODELS:
            rs = [r for r in rows if r["model"] == m and pred(r)]
            cells.append(
                f"{mean(own(rs))} / {mean(oth(rs))} / {auc(own(rs), oth(rs)):.2f} (n={len(rs)})"
            )
        L.append(f"| {g} | " + " | ".join(cells) + " |")
    worst = sorted(
        (r for r in rows if not r["errors"]),
        key=lambda r: r["scores"][r["cat"]] - r["scores"][OTHER[r["cat"]]],
    )[:5]
    L += ["", "CV bị phân biệt kém nhất (điểm đúng ngành − khác ngành):"]
    L += [
        f"- {r['model']}: {r['cv']} ({r['lang']}, {r['fmt']}): đúng {r['scores'][r['cat']]:.0f}, khác {r['scores'][OTHER[r['cat']]]:.0f}"
        for r in worst
    ]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    md = main(int(sys.argv[1]) if len(sys.argv) > 1 else 50)
    (Path(__file__).parents[3] / "docs" / "eval-sample-50.md").write_text(md, encoding="utf-8")
    print(md)
