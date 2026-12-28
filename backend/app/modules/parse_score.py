"""M3 + M8: one LLM call that parses a redacted CV into a profile and scores it."""

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime

from app.ai import prompts
from app.ai.client import CallContext, complete_json
from app.ai.schemas import Criterion, CriterionScore, ParseScoreOutput, Profile

NO_EVIDENCE = "Không tìm thấy trong CV"
UNVERIFIED_CAP = 5


@dataclass
class ScoredCv:
    profile: Profile
    breakdown: list[dict[str, object]]
    total: float
    summary: str
    model: str


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return re.sub(r"[\W_]+", " ", s).strip()


def evidence_found(evidence: str, cv_text: str) -> bool:
    ev = _norm(evidence)
    return bool(ev) and ev in _norm(cv_text)


def build_system_prompt(criteria: list[Criterion], ui_language: str = "Vietnamese") -> str:
    # Static per job so the provider prefix cache hits across a batch; the CV goes in the user turn.
    base = prompts.load(prompts.PARSE_SCORE_VERSION)
    base = base.replace("{ui_language}", ui_language).replace(
        "{today}", datetime.now(UTC).strftime("%Y-%m")
    )
    crit = json.dumps(
        [c.model_dump(include={"id", "name", "description", "kind"}) for c in criteria],
        ensure_ascii=False,
    )
    return f"{base}\n\nCriteria:\n{crit}"


def compute_total(criteria: list[Criterion], scores: dict[str, int]) -> float:
    total_weight = sum(c.weight for c in criteria)
    if not total_weight:
        return 0.0
    got = sum(scores.get(c.id, 0) * c.weight for c in criteria)
    return round(got / (10 * total_weight) * 100, 1)


def finalize(
    criteria: list[Criterion], out: ParseScoreOutput, cv_text: str
) -> tuple[list[dict[str, object]], float]:
    """Align LLM scores with criteria, verify evidence, compute the weighted total (0-100)."""
    by_id: dict[str, CriterionScore] = {s.criterion_id: s for s in out.scores}
    breakdown: list[dict[str, object]] = []
    effective: dict[str, int] = {}
    for c in criteria:
        s = by_id.get(c.id)
        if s is None:
            s = CriterionScore(criterion_id=c.id, score=0, reason=NO_EVIDENCE, evidence="")
        verified = evidence_found(s.evidence, cv_text) if s.evidence else False
        score = s.score
        if score > 0 and not verified:
            score = min(score, UNVERIFIED_CAP)
        effective[c.id] = score
        breakdown.append(
            {
                "criterion_id": c.id,
                "name": c.name,
                "kind": c.kind,
                "weight": c.weight,
                "score": score,
                "model_score": s.score,
                "reason": s.reason or (NO_EVIDENCE if score == 0 else ""),
                "evidence": s.evidence,
                "evidence_verified": verified,
            }
        )
    return breakdown, compute_total(criteria, effective)


def parse_and_score(ctx: CallContext, criteria: list[Criterion], redacted_text: str) -> ScoredCv:
    system = build_system_prompt(criteria)
    out, model = complete_json(ctx, system, "CV:\n" + redacted_text, ParseScoreOutput)
    breakdown, total = finalize(criteria, out, redacted_text)
    return ScoredCv(
        profile=out.profile, breakdown=breakdown, total=total, summary=out.summary, model=model
    )
