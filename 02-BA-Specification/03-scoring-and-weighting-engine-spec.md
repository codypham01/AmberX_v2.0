# 03 — Scoring & Weighting Engine Spec

## 1. Purpose and principle

The Scoring Engine converts **AI-extracted evidence** plus a **stored scoring configuration** into a number, a band, a confidence figure, and a coverage figure — deterministically.

> **AD-1 restated:** Claude assesses evidence per criterion. The platform computes the score. The model never returns the final number, and if it did, the engine would ignore it.

This separation is what makes scores consistent (same input → same output), auditable (every point traceable), configurable (weights are data, not code), and reproducible (a historical score can be recomputed from stored inputs).

## 2. Inputs and outputs

| Direction | Item | Source |
|---|---|---|
| Input | `criterion[]` for the active `criteria_version` | Configuration ([02](02-data-model-spec.md) §3.5) |
| Input | `mandatory_rule[]` | Configuration ([02](02-data-model-spec.md) §3.6) |
| Input | `band_thresholds` | Configuration / template |
| Input | `ai_analysis.criterion_assessments[]` | Validated model output ([04](04-claude-integration-spec.md)) |
| Input | `candidate.professional_profile` | Parsed, deterministic fields (years, education level, location) |
| Output | `match_score` + `score_breakdown_item[]` | [02](02-data-model-spec.md) §5 |

**Determinism requirement `SPEC-SCORE-001`:** Given identical inputs and `engine_version`, the engine must produce byte-identical outputs. No randomness, no wall-clock dependence, no external calls.

## 3. The matching pipeline

Scoring runs as an ordered pipeline. Each stage produces evidence-backed sub-results that the aggregation step consumes. Stages are recorded per breakdown item so a recruiter can see *which* logic produced a line.

| # | Stage | Type | What it does |
|---|---|---|---|
| 1 | **Hard Filter** | Deterministic | Evaluates `mandatory_rule[]` against parsed fields and AI assessments. Produces `mandatory_status` and per-rule findings. |
| 2 | **Semantic Skill Matching** | AI-assisted | Matches conceptually equivalent terms — "Asset Management" ≈ "Enterprise Asset Management" ≈ "EAM" — instead of requiring literal string matches. Produces per-skill match state and evidence. |
| 3 | **Experience Matching** | Hybrid | Scores depth, recency, and relevance of experience against the required years/seniority. Years come from parsed data; relevance comes from AI assessment. |
| 4 | **Industry / Domain Matching** | AI-assisted | Scores overlap between the candidate's industry history and the JD's domain. |
| 5 | **Credentials Matching** | Hybrid | Education level and certifications: presence is deterministic, equivalence ("MSc ≈ Master's") is AI-assisted. |
| 6 | **Location & Language** | Deterministic | Compares generalized location (resolved through `location_reference`, including the 2025 VN provincial merger — [14](14-talent-supply-and-jd-effectiveness-spec.md) §4.1) and stated language levels against requirements. Stated relocation willingness or remote preference counts only when `cv_explicit`. Talent-supply analytics ([14](14-talent-supply-and-jd-effectiveness-spec.md)) never feed this stage. |
| 7 | **Profile Quality** *(P1)* | Hybrid | JD-independent signal: career progression coherence, tenure stability, unexplained gaps. Contributes only if the configuration defines a criterion for it. |

`SPEC-SCORE-002` — A candidate failing a `hard_reject` mandatory rule is **not** removed from the list. Stages 2–7 still run, the candidate is scored, and the failure is displayed prominently. Hiding a candidate is a recruiter action, never an engine action.

## 4. Score computation

### 4.0 Scoring formula (per user)

*Added 2026-12-17, from pilot findings #1–#8 and #15 and the TA survey ([05-Product-Strategy/08](../05-Product-Strategy/08-ta-survey-results.md)).*

The tunable parameters of this section live in a **scoring formula**, not in code. AmberX ships a default (`amberx-default`); each user confirms it on first use or answers a questionnaire and saves their own. A requisition is scored with the formula snapshotted into it on first scoring, so re-scoring a past requisition reproduces its numbers (`SPEC-SCORE-001`). Files and questionnaire: `.claude/skills/amberx-screen/scoring/`.

| Part | Locked or changeable | Default |
|---|---|---|
| No auto-reject; protected attributes never scored; quotes required; anonymise first; weighted sum with Σ weights = 100 | **Locked** (shown to and confirmed by the user, never changeable) | — |
| How `unknown` counts (§4.1) | Changeable | neutral 50, with a score range shown |
| Matched scale for experience (§4.1) | Changeable | 80 at the threshold + up to 20 above it |
| Partial scale (§4.1) | Changeable | 40 + 40 × ratio |
| Thin-CV rule (§4.6) | Changeable | < 50% of criteria or < 50% of weight with data → `needs_review` |
| Unverifiable `hard_reject` rule (§4.6) | Changeable | → `needs_review` |
| `score_penalty` (§4.4) | Changeable | **Off**: a failed penalty rule becomes a warning |
| Rank `needs_review` after verified candidates | Changeable | On |

`SPEC-SCORE-007` — The engine refuses to score until the user has confirmed a formula (both its locked and changeable parts). Every score record carries the formula reference (`formula_id@version`).

### 4.1 Per-criterion raw score

Each criterion receives `raw_score ∈ [0, 100]` from its stage:

| `match_state` | `raw_score` (default formula) | Notes |
|---|---|---|
| `matched` | Experience: `base + max_bonus × excess` = 80 + 20 × min(1, (years − threshold) ÷ threshold ÷ full_bonus_at_excess_ratio), averaged over the year keys. Other criteria: `base + max_bonus` = 100 | Pilot finding #4: 9 years and 5 years no longer both saturate at 100 |
| `partially_matched` | `partial.min + (partial.max − partial.min) × ratio` = 40 + 40 × ratio | Ratio = years ÷ threshold, or skills held ÷ skills required; 0.5 when no ratio can be computed (finding #5) |
| `not_matched` | 0 | Confirmed absence, evidenced |
| `unknown` | Formula `unknown.policy` | See below — the default is **not** zero |

**`unknown_score_policy`** (the formula's `unknown.policy`; a criterion may still set `zero` explicitly in its requisition):

| Policy | Behavior | Use when |
|---|---|---|
| `neutral_partial` (default; formula value `neutral`) | `raw_score = neutral_value` (default 50), and the criterion is excluded from evidence coverage | Missing data should not be read as a negative |
| `zero` | `raw_score = 0` | The organization explicitly treats "not stated" as "not held" for this criterion |
| `exclude_and_renormalize` (formula value `exclude`) | The criterion is removed and remaining weights are renormalized to 100% | The criterion is irrelevant for this candidate (e.g. a certification the role later dropped) |

`SPEC-SCORE-003` — `zero` must never be the system default for any criterion. Selecting it is an explicit configuration act, recorded in the audit log.

**Score range.** When any criterion is `unknown` and `unknown.show_range` is on, the engine also reports `score_range = [low, high]`: the score with every unknown criterion at 0 and at 100 (after any hard-reject ceiling). The range shows how much of the score is unverified (finding #3) without changing the score.

### 4.2 Evidence-required adjustment

If `criterion.evidence_required = true` and the only support is `ai_inferred`, the raw score is capped:

```
raw_score = MIN(raw_score, evidence_inference_cap)     // default cap = 70
```

The cap and its reason appear in the breakdown item's `notes`.

### 4.3 Weighted aggregation

```
base_score = Σ ( raw_score_i × weight_pct_i ) / 100        for all criteria i
```

With `Σ weight_pct = 100` enforced at configuration time (`INV-CRIT-01`), `base_score ∈ [0, 100]`.

### 4.4 Mandatory-rule effects

Applied after aggregation, in this order:

| `failure_action` | Effect on score | Effect on status |
|---|---|---|
| `warning_only` | None | `mandatory_status = warning`; finding shown |
| `score_penalty` | Only when the formula has `score_penalty.enabled = true`: `score = base_score × (1 − penalty_pct/100)` per failed rule, applied multiplicatively. **Off in the default formula**: the rule is shown as a warning, because the linked criterion already scores the shortfall (finding #6) | `failed_penalty` (or `warning` when off) |
| `hard_reject` | `score = MIN(base_score, hard_reject_ceiling)` — default ceiling **59**, i.e. the top of the `low` band | `failed_hard` |

```
final_score = ROUND( apply_mandatory_effects( base_score ), 2 )
```

Rationale for a ceiling rather than a forced zero: a hard-reject failure must make the candidate unmistakably non-viable in ranking, while preserving the informative content of the rest of the score — a recruiter reconsidering a relaxed requirement can still see how strong the candidate otherwise was.

`SPEC-SCORE-004` — When a rule's condition cannot be evaluated because the underlying data is missing, `unknown_treatment` governs (default `treat_as_warning`). An unevaluable rule must never be silently treated as failed.

### 4.5 Band assignment

```
band = excellent  if final_score ≥ thresholds.excellent   (default 90)
       strong     if final_score ≥ thresholds.strong      (default 80)
       good       if final_score ≥ thresholds.good        (default 70)
       moderate   if final_score ≥ thresholds.moderate    (default 60)
       low        otherwise
```

Thresholds are per-requisition configurable and stored in `scoring_template_snapshot`. Changing them changes labels only — never the underlying score.

### 4.6 Needs review

A candidate who is not hard-rejected gets `band = needs_review` ("Cần xem xét") when either holds:

- **Thin CV** (formula `thin_cv`): fewer than `min_known_criteria_pct` of the criteria, or less than `min_known_weight_pct` of the weight, have data (findings #1, #2). Its `confidence_level` is then forced to `low`.
- **Unverifiable must-have** (formula `unknown_hard_rule = needs_review`): a `hard_reject` rule evaluates to `unknown`, for example a one-line self-claim without project, year or role (findings #8, #15).

The score is **not** changed (`SPEC-SCORE-006`); `score_band` keeps the band the score alone would give, and `review_reasons` lists why. With `needs_review_ranked_after_verified` on, these candidates rank after the verified ones and before hard-rejected ones. The open questions go to the screening call sheet. Every score record also carries `known_criteria` ("x/y") and `known_weight_pct`.

## 5. Confidence Score

Confidence answers *"how much should this number be trusted?"* and is computed independently of the score itself. A low-confidence 90 and a high-confidence 90 must be visually and numerically distinguishable.

```
confidence_score = ROUND( 100 × (
      w_completeness × field_completeness
    + w_parse        × parse_quality
    + w_evidence     × evidence_directness
    + w_consistency  × source_consistency
), 0 )
```

| Component | Definition | Default weight |
|---|---|---|
| `field_completeness` | Share of criteria whose required input fields were present at all | 0.30 |
| `parse_quality` | Normalized parse/OCR confidence for the fields actually used in scoring | 0.25 |
| `evidence_directness` | Share of scored criteria supported by `cv_explicit` evidence rather than inference | 0.30 |
| `source_consistency` | 1 − (conflicting fields ÷ merged fields); 1.0 when the candidate has a single source | 0.15 |

Derived level (thresholds configurable):

| `confidence_score` | `confidence_level` |
|---|---|
| ≥ 80 | `high` |
| 55 – 79 | `medium` |
| < 55 | `low` |

Typical low-confidence causes, surfaced verbatim to the user: incomplete CV, ambiguous JD requirements, missing employment dates, skills listed without supporting experience, conflicting data across merged sources, low OCR quality.

## 6. Evidence Coverage

```
evidence_coverage_pct = 100 × ( scored criteria backed by cv_explicit evidence )
                              ÷ ( total scored criteria )
```

Criteria resolved to `unknown` under `neutral_partial` are excluded from the denominator; criteria scored from `ai_inferred` evidence count in the denominator but not the numerator.

`SPEC-SCORE-005` — Evidence Coverage must be displayed anywhere `overall_score` is displayed, including list views, comparison tables, and exports. There is no view in which a bare score is acceptable.

`SPEC-SCORE-006` — Low Evidence Coverage must never be converted into a score penalty. A thin-evidence candidate is *unverified*, not *unqualified*; the recruiter decides, informed by the figure.

**Worked contrast:** Candidate A scores 91 with 60% coverage; Candidate B scores 89 with 96% coverage. Ranked by score alone, A leads. The UI must make the coverage difference immediately visible so the recruiter can judge that B is the better-evidenced comparison.

## 7. Worked example

**Configuration** (SAP Consultant – Standard, `criteria_version = 3`):

| Criterion | Weight | Evidence required |
|---|---:|---|
| Relevant Experience | 30% | yes |
| Technical Skills | 25% | yes |
| Industry Experience | 15% | no |
| Education | 10% | no |
| Certification | 10% | yes |
| Location | 5% | no |
| Soft Skills | 5% | no |

**Mandatory rules:** ≥5 years SAP (`score_penalty`, 15%), S/4HANA experience (`hard_reject`), English proficiency (`warning_only`).

**Candidate CAND-000412 assessments:**

| Criterion | State | Raw | Provenance | Weighted |
|---|---|---:|---|---:|
| Relevant Experience | matched | 93 | cv_explicit | 27.90 |
| Technical Skills | matched | 92 | cv_explicit | 23.00 |
| Industry Experience | partially_matched | 87 | cv_explicit | 13.05 |
| Education | matched | 90 | cv_explicit | 9.00 |
| Certification | partially_matched | 70 | ai_inferred → capped at 70 | 7.00 |
| Location | matched | 80 | cv_explicit | 4.00 |
| Soft Skills | unknown | 50 | missing | 2.50 |

```
base_score            = 86.45
mandatory: 5+ yrs SAP → met (7 years, cv_explicit)
mandatory: S/4HANA    → met (cv_explicit)
mandatory: English    → unknown → warning only, no score effect
final_score           = 86.45  → band = strong
evidence_coverage     = 6 of 6 scored criteria backed (soft skills excluded) minus 1 inferred
                      = 5/6 = 83.3%
confidence_score      = 84 → high
mandatory_status      = warning
```

The recruiter sees: **86.45 / 100 · Strong Match · Confidence High (84) · Evidence Coverage 83% · ⚠ English proficiency not confirmed — validate with candidate.**

## 8. Recalculation and versioning

| Trigger | Engine behavior |
|---|---|
| Weight changed | `criteria_version++`; affected scores marked `is_stale`; recalculation uses **stored evidence** — no AI call |
| Criterion added | `criteria_version++`; if no stored evidence covers the new criterion, only affected candidates are re-sent to Claude |
| Criterion removed | `criteria_version++`; recompute from stored evidence |
| Band thresholds changed | `criteria_version++`; scores unchanged, bands re-derived |
| Mandatory rule changed | `criteria_version++`; recompute from stored evidence |
| New CV version for the same candidate | New parse → new anonymization → new AI analysis → new score |
| Engine version upgraded | Existing scores retain their `engine_version`; recomputation is an explicit, audited operation, never a silent backfill |

`SPEC-SCORE-007` — Recalculation always re-runs the full pipeline for the affected candidate. Incremental patching of a previous score is prohibited (it drifts from the deterministic definition).

`SPEC-SCORE-008` — A stale score remains visible with a persistent stale indicator until recalculated. It is never hidden, blanked, or silently recomputed in the background without the result being attributed to the new version.

## 9. Override semantics

| Rule | Behavior |
|---|---|
| Storage | An override is written to `match_score.override`; `overall_score` is never mutated |
| Display | The override value is shown as primary, with the AI/engine value retrievable in one interaction and labelled as such |
| Ranking | Ranking uses the override value when present; the list must indicate that the position reflects a manual override |
| Reason | A reason is required; it is stored on both `match_score.override` and `candidate_decision` |
| Analytics | Override rate is a tracked KPI ([12](12-success-metrics-and-kpis-spec.md)); overrides never rewrite historical AI outputs |
| Reversal | Removing an override restores the engine value; both actions are audited |

## 10. Ranking rules

| Aspect | Rule |
|---|---|
| Default sort | `effective_score` (override if present, else `overall_score`) descending |
| Tie-break order | 1) `evidence_coverage_pct` desc, 2) `confidence_score` desc, 3) mandatory status (`passed` before `warning` before failures), 4) earliest `cv_received` |
| Secondary sorts | Any criterion's `raw_score`, location, education, certification, mandatory status |
| Filters | Filters narrow the ranked list; they never alter a score |
| Failed candidates | `hard_reject` failures sort below all passing candidates regardless of score, with the failure reason visible |
| Needs review | When the formula's `needs_review_ranked_after_verified` is on, `needs_review` candidates (§4.6) sort after verified candidates and above `hard_reject` failures, with their reasons visible. Their score is unchanged |
| Stale scores | Sortable, but marked; a list containing stale scores shows a "recalculate all" affordance |

## 11. Prohibited scoring inputs

`SPEC-SCORE-009` — The engine must reject a configuration whose criterion or mandatory rule references any of: name, photograph, gender, age or date of birth, marital or family status, pregnancy, religion, ethnicity or race, nationality (except where a documented legal work-authorization requirement applies), disability or health, political affiliation, sexual orientation, or the presence/format/quality of contact details.

`SPEC-SCORE-010`: CV signals ([15](15-cv-signals-and-hiring-outcome-spec.md)), such as length, summary, quantified-achievement count, employment gaps, photo detected, and employer or school brand, are **not** scoring inputs and are never read by the engine, ranking, or tie-break. A recruiter who wants one reflected must add an ordinary, job-related criterion through the versioned configuration flow.

This is enforced at configuration-save time — not only at scoring time — so a prohibited criterion can never enter a stored template. Attempts are recorded in the audit log.

## 12. Testable invariants (QA checklist)

| # | Invariant |
|---|---|
| T-1 | `Σ weighted_contribution` reconciles to `base_score` within 0.01 for every score |
| T-2 | `final_score` differs from `base_score` only via a documented mandatory effect present in `mandatory_findings` |
| T-3 | Re-running the engine on stored inputs reproduces `overall_score`, `confidence_score`, and `evidence_coverage_pct` exactly |
| T-4 | Every `score_breakdown_item` has at least one evidence entry or an explicit `unknown` state |
| T-5 | No breakdown item references a prohibited attribute (§11) |
| T-6 | Two candidates with identical professional evidence and different identity data receive identical scores |
| T-7 | Changing only band thresholds changes `band` and never `overall_score` |
| T-8 | An override never mutates `overall_score`, and the original is retrievable |
