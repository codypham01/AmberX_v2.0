# Drafting `requisition.json` from the JD

Worked example: `07-Pilot-Test-Run/03-config/requisition.json`. Full rules: `02-BA-Specification/03-scoring-and-weighting-engine-spec.md`.

## Criteria

| Field | Rule |
|---|---|
| `criterion_id` | `crit_<snake_case>`, unique |
| `name` | Short label in the user's language |
| `metric_type` | One of `experience`, `technical_skills`, `industry`, `certification`, `education`, `language`, `location`, `soft_skills`, `custom` |
| `classification` | `mandatory` or `preferred` (a label only; the effect of being mandatory comes from `mandatory_rules`) |
| `weight_pct` | Integers. **All weights must sum to 100.** Put most of the weight on what the JD says is required |
| `expected_value` | See below |
| `evidence_required` | `true` when the JD needs proof (experience, skills, certifications). With `true`, a criterion backed only by inference is capped at `evidence_inference_cap` |
| `unknown_score_policy` | Leave `neutral_partial`: the user's scoring formula decides how unknown criteria count. To override it for one criterion: `zero` (counts 0) or `exclude_and_renormalize` (left out, the rest re-weighted). Any other value is refused |

**Propose the weights yourself.** The recruiters surveyed ([08 §3.3](../../../../05-Product-Strategy/08-ta-survey-results.md), n = 4) keep criteria lists but never weights, so don't ask them to invent any. Start from what they rated: relevant experience and technical skills highest, then language and same industry, then location, with education and certificates lowest. Adjust to what this JD stresses, say why in one line, and let the recruiter correct it at Gate 1.

`expected_value` per metric type. The engine computes `partially_matched` from the first two; for the others you decide the state from the evidence:

- `experience`: `{"min_<x>_years": N, ...}`, one key per kind of experience. Example: `{"min_sap_years": 5, "min_eam_years": 3}`. The profile must then carry `<x>_years` with the same `<x>` (`sap_years`, `eam_years`).
- `technical_skills`: `{"skills": ["...", "..."]}`. The profile's `skills_normalized` must use **exactly these strings**.
- `industry`: `{"industries": [...]}` · `certification`: `{"certifications": [...]}` · `education`: `{"min_level": "bachelor", "field": "..."}` · `language`: `{"language": "English", "min_level": "B2"}` · `location`: `{"city": "...", "country": "..."}`.

**Never** create a criterion for age, gender, marital status, religion, ethnicity, health, appearance, photo or place of origin. The engine refuses the config (SEP-2). If the JD asks for one ("nam, dưới 35 tuổi"), leave it out and tell the user that it is discriminatory and cannot be scored.

## Mandatory rules

| Field | Rule |
|---|---|
| `mandatory_rule_id` | `mr_<snake_case>` |
| `linked_criterion_id` | An existing `criterion_id` |
| `condition` | Either `{"field": "<profile field>", "op": ">=", "value": N}` (deterministic, from the profile) with `op` one of `>=`, `>`, `==`, or `{"source": "ai_finding"}` (you report met / not_met / unknown in `mandatory_findings`) |
| `failure_action` | `hard_reject` (score capped at `hard_reject_ceiling`, the candidate is still shown) or `warning_only`. `score_penalty` (needs `penalty_pct`) only works when the user's formula has `score_penalty.enabled = true`; otherwise the engine treats it as a warning |
| `unknown_treatment` | `treat_as_warning` (default) |

Only make a rule when the JD calls something a must-have. Keep `hard_reject` for true deal-breakers.

## Formula points to keep in mind at Gate 1

The formula itself is the user's (see `../scoring/README.md`); name it in one line at Gate 1. Two points still depend on how you draft and assess:

1. **A threshold that is a must-have but not a deal-breaker** (5 years, but 4.5 is fine): don't make it a rule. The experience criterion already scores 4.5 years lower. Use `warning_only` if the recruiter wants it flagged.
2. **`hard_reject` with `source: ai_finding`:** when you assess, mark the rule `met` only if there is context (project, year, role). A one-line self-claim is `unknown` (finding #8); with the default formula that puts the candidate in **Cần xem xét** and the question goes to the call sheet.

## Approval

```json
"approval": { "approved_by": "recruiter", "approved_at": "2026-12-10", "notes": "Raised English to 10%, removed location rule" }
```

Fill this in only after the user has explicitly approved. Bump `criteria_version` when criteria change after a scoring run.
