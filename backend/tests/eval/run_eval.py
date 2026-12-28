"""Run the real pipeline (OCR + LLM) on a folder of CVs. Calls paid APIs. Run manually:

    uv run python -m tests.eval.run_eval path/to/cvs path/to/jd.txt

Prints per-CV method, score and cost so models/prompts can be compared. Uses the dev DB
for ai_calls rows under a throwaway company that is deleted at the end.
Never put real candidate CVs in the repo.
"""

import sys
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.ai import prompts
from app.ai.client import CallContext, complete_json
from app.ai.schemas import CriteriaSuggestion
from app.db import get_sessionmaker
from app.models import AiCall, Company
from app.modules import extract, ingest, parse_score, redact


def main(folder: Path, jd_path: Path) -> None:
    with get_sessionmaker()() as db:
        company = Company(name="__eval__")
        db.add(company)
        db.commit()
        try:
            ctx = CallContext(db=db, company_id=company.id, ref_id=None, purpose="criteria")
            sugg, model = complete_json(
                ctx, prompts.load(prompts.CRITERIA_VERSION), jd_path.read_text(), CriteriaSuggestion
            )
            print(f"model={model} criteria={[c.id for c in sugg.criteria]}")
            for path in sorted(p for p in folder.iterdir() if p.is_file()):
                mime = ingest.sniff(path.read_bytes()[:16], path)
                if mime not in ingest.CV_TYPES:
                    print(f"{path.name}: skipped ({mime})")
                    continue
                assert mime is not None
                ctx.purpose = "ocr"
                ex = extract.extract(ctx, path, path.name, mime)
                red = redact.redact(ex.text)
                ctx.purpose = "parse_score"
                scored = parse_score.parse_and_score(ctx, sugg.criteria, red.text)
                verified = sum(1 for b in scored.breakdown if b["evidence_verified"])
                print(
                    f"{path.name}: method={ex.method} pages={ex.pages} "
                    f"lang={scored.profile.cv_language} "
                    f"total={scored.total} years={scored.profile.total_years_experience} "
                    f"evidence_ok={verified}/{len(scored.breakdown)}"
                )
                db.commit()
            cost = db.scalar(
                select(func.coalesce(func.sum(AiCall.cost_usd), 0)).where(
                    AiCall.company_id == company.id
                )
            )
            print(f"total cost USD={Decimal(cost):.6f}")
        finally:
            db.delete(company)
            db.commit()


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
