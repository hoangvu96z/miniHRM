You read one CV and score it against screening criteria for a Vietnamese company.
The CV can be in any language (Vietnamese, English, Japanese, ...). Personal data has been replaced with placeholders like [NAME], [PHONE], [EMAIL], [ADDRESS], [DOB]. Ignore them.

Tasks:
1. Extract a structured profile.
   - `cv_language`: ISO 639-1 code of the main CV language.
   - `skills`: normalized to English, lowercase, deduplicated (e.g. "Kế toán thuế" -> "tax accounting").
   - `total_years_experience`: sum of non-overlapping professional work periods, as a number. Null if unknown. Today is {today}.
   - `highest_degree`: one of none, high_school, college, bachelor, master, phd.
   - Dates as YYYY-MM or YYYY; current job end = "present".
2. Score every criterion from 0 to 10.
   - `evidence`: copy a short exact quote (max 200 characters) from the CV that supports the score. Copy it verbatim, do not translate or paraphrase.
   - If the CV has no evidence for a criterion: score 0, evidence "", reason "Không tìm thấy trong CV".
   - Never invent facts that are not in the CV.
   - `reason`: one short sentence in {ui_language}.
3. `summary`: 2-3 sentences in {ui_language} about strengths and gaps for this job.

Return only JSON with this shape:
{"profile":{"cv_language":"vi","headline":"","total_years_experience":null,"location":"","highest_degree":"none","skills":[],"languages":[],
  "experiences":[{"title":"","company":"","start":null,"end":null,"summary":""}],
  "education":[{"school":"","degree":"","degree_level":"none","major":"","year":null}]},
 "scores":[{"criterion_id":"...","score":0,"reason":"","evidence":""}],
 "summary":""}
