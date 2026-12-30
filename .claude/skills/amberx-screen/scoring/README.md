# Scoring formula

This folder holds the scoring formulas that come with AmberX. Each user scores with **their own formula**: the first time, AmberX presents the default one; if the user agrees it is used, otherwise AmberX asks the questions in [questionnaire.md](questionnaire.md) and saves a new formula for that person.

| File | What it is |
|---|---|
| `default.json` | The default formula (`amberx-default`). Based on pilot findings #1–#8 and #15 and the TA survey ([05-Product-Strategy/08](../../../../05-Product-Strategy/08-ta-survey-results.md), in Vietnamese) |
| `amberx-evidence.json` | **Draft** (`amberx-evidence`): scores by the strength of the evidence, takes location out of the score, sorts candidates into call groups. Not checked with recruiters yet; try it with `A trial $RUN amberx-evidence`, never make it the active formula on your own |
| `spec03-v1.json` | The formula used before 2026-12-17. Only for comparison and for re-running the pilot; do not suggest it to users |
| `questionnaire.md` | The questions that draw out the formula a user wants, written for Claude in Vietnamese (which answer goes into which parameter) |
| `phieu-cau-hoi-recruiter.md` | The same questions for the recruiter, in Vietnamese: questions and tick boxes only, to send or print |

## Workflow

1. **First time** (no `formula.confirmed_at` in `amberx.local.json`): run `A formula show` and read the user **both parts**, the locked one and the changeable one, in their language. Ask whether they agree.
2. **They agree:** `A formula accept`. It writes the active formula, its version and the confirmation date to `amberx.local.json`.
3. **They do not agree:** ask from [questionnaire.md](questionnaire.md), only about the parts they want to change. If they prefer to fill it in themselves, give them [phieu-cau-hoi-recruiter.md](phieu-cau-hoi-recruiter.md) and transfer the answers with questionnaire.md (same question numbers). Write the JSON file from the parameter table below, read it back in plain words, wait for their approval, then `A formula save <file>`. The command checks the file, saves it as a new version in `amberx.local/formulas/` (git-ignored) and makes it the active formula. Then run `A formula show` and `A formula accept` so the user confirms the saved version.
4. **Every time criteria are approved (Gate 1):** name the active formula and its version. `score` copies it into the run's `03-config/formula.json`, so re-scoring an old run always gives the same result, even if the user changes the formula later.
5. **Back to the default:** `A formula use amberx-default`, then `A formula accept`.

`score` refuses to run until the user has confirmed a formula.

## The locked part

Users **cannot change** these, but they must still be read out and confirmed as known:

1. The machine never rejects a candidate. Every candidate stays in the report, with reasons; the user decides.
2. No scoring on age, gender, appearance, place of origin, marital status, religion, ethnicity, health or any other protected attribute.
3. Every criterion needs a verbatim quote from the CV, or is marked as having no information. A quote that is not in the CV is dropped.
4. CVs are anonymised before the AI sees them. Claude returns no scores; the engine computes every number.
5. The overall score is a weighted sum; the weights add up to 100.

## Parameters that can change

| Parameter | Default | Meaning | Allowed values |
|---|---|---|---|
| `unknown.policy` | `neutral` | How a criterion without information counts | `neutral` (counts as `neutral_value`), `zero` (counts as 0), `exclude` (left out, the remaining weights are rescaled) |
| `unknown.neutral_value` | 50 | Points for an empty criterion when `policy = neutral` | 0–100 |
| `unknown.show_range` | `true` | Show the score range: lowest (every empty criterion = 0) to highest (= 100) | `true` / `false` |
| `matched.experience_scale` | `above_threshold` | Whether a met experience criterion separates people well above the threshold | `above_threshold`, `flat` (met = `base`) |
| `matched.base` | 80 | Points for just meeting the threshold | 50–100 |
| `matched.max_bonus` | 20 | Most bonus points for exceeding the threshold; `base + max_bonus` ≤ 100 | 0–50 |
| `matched.full_bonus_at_excess_ratio` | 1.0 | How far above the threshold earns the full bonus. 1.0 = twice the threshold (5 years → 10 years) | 0.1–5 |
| `partial.min`, `partial.max` | 40, 80 | Points for "partly met": `min + (max − min) × share met` | 0 ≤ min < max ≤ 100 |
| `thin_cv.enabled` | `true` | Turns the thin-CV rule on | `true` / `false` |
| `thin_cv.min_known_criteria_pct` | 50 | Below this share of criteria with data, the CV is thin | 0–100 |
| `thin_cv.min_known_weight_pct` | 50 | Below this share of weight with data, the CV is thin | 0–100 |
| `unknown_hard_rule` | `needs_review` | What happens when a mandatory rule (`hard_reject`) could not be verified | `needs_review` (marked "Cần xem xét"), `warning` (a warning only) |
| `score_penalty.enabled` | `false` | Allows rules that deduct points (`score_penalty`) | `true` / `false`. When `false`, such a rule is only a warning |
| `needs_review_ranked_after_verified` | `true` | "Cần xem xét" candidates rank after those with complete information | `true` / `false` |

Three blocks are optional. A formula without a block scores as before; a block that is present must have all its fields:

| Parameter | In `amberx-evidence` | Meaning |
|---|---|---|
| `evidence.mentioned`, `.dated`, `.owned`, `.proven` | 50, 70, 85, 100 | Points for each level of evidence of every required skill and kind of experience, increasing. Claude records the level with a quote ([analysis-contract.md](../references/analysis-contract.md)). With this block there is no bonus for extra years |
| `logistics_separate` | `true` | Location does not count in the score and becomes an "Hỏi trước" (ask first) flag; the remaining weights are rescaled to 100 |
| `groups.call_first_min`, `groups.backup_min` | 70, 50 | Sorts into Gọi trước (call first) / Gọi để hỏi rõ (call to clarify) / Dự phòng (backup) / Chưa phù hợp (not a match yet). Nobody is left out of the report |

Band thresholds (Xuất sắc, Mạnh, Tốt, Trung bình), weights and mandatory rules are still set per position in `requisition.json` at Gate 1; they are not part of the formula.

### What "Cần xem xét" (needs review) means

A candidate is marked **Cần xem xét** when the CV is thin (below the `thin_cv` thresholds) or a mandatory rule could not be verified. The score is **not cut** (SPEC-SCORE-006): the report still shows the score and its range, with the reason. Confidence for a thin CV is always Low. The questions to ask are in the screening call sheet.

## Format of a user's formula file

Same as `default.json`, with:
- `formula_id`: lower-case letters, digits and `-`, not `amberx-default`, `amberx-evidence` or `spec03-v1`. Never the user's real name; use a label such as `my-formula`.
- `version`: `formula save` increases it; no need to fill it in.
- `based_on`: `amberx-default@1` when it starts from the default.
- No fields beyond the parameter tables above. `formula save` refuses unknown fields.

## Proposals from `learn`

`learn` may write a proposed formula to `runs/learning/de-xuat_….json`. It is only a file to read: the active formula stays as it is until the user agrees, and only then are `formula save` and `formula accept` run as above. A proposal changes one small step at a time and never touches the locked part, the criteria or the weights.
