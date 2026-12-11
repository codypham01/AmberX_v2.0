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
| `unknown_score_policy` | `neutral_partial` (unknown = 50) is the spec default. Use `zero` only if the recruiter asks |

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
| `condition` | Either `{"field": "<profile field>", "op": ">=", "value": N}` (deterministic, from the profile) or `{"source": "ai_finding"}` (you report met / not_met / unknown in `mandatory_findings`) |
| `failure_action` | `hard_reject` (score capped at `hard_reject_ceiling`, the candidate is still shown), `score_penalty` (needs `penalty_pct`), or `warning_only` |
| `unknown_treatment` | `treat_as_warning` (default) |

Only make a rule when the JD calls something a must-have. Keep `hard_reject` for true deal-breakers.

## Two open formula issues to tell the recruiter at Gate 1

From the pilot findings (not decided yet):

1. **`score_penalty` is a flat percentage.** Missing a threshold by a small margin costs as much as missing it by a lot (finding #6). Suggest `warning_only` when the threshold is soft.
2. **`hard_reject` with `source: ai_finding` accepts a one-line self-claim** (finding #8). When you assess, mark the rule `met` only if there is context (project, year, role). Otherwise mark it `unknown`.

## Approval

```json
"approval": { "approved_by": "recruiter", "approved_at": "2026-12-10", "notes": "Raised English to 10%, removed location rule" }
```

Fill this in only after the user has explicitly approved. Bump `criteria_version` when criteria change after a scoring run.
