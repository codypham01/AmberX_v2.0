# Findings after the REQ-2026-001 trial run (synthetic data)

> English version of [REQ-2026-001_phat-hien-sau-chay-thu.md](REQ-2026-001_phat-hien-sau-chay-thu.md). Both versions carry the same content.

Scoring report (Vietnamese): [REQ-2026-001_bao-cao-cham-diem.md](REQ-2026-001_bao-cao-cham-diem.md). The engine ran the formulas in `02-BA-Specification/03` correctly, and all 5 candidates passed invariants T-1, T-2, T-3, T-4, T-7. The issues below are in the **design of the formulas in the spec**, not code bugs.

## To decide before running real data

| # | Finding | Example in this run | Suggestion |
|---|---|---|---|
| 1 | **Evidence Coverage does not detect thin CVs.** `unknown` criteria are excluded from the denominator, so the less information a CV has, the more easily coverage reaches 100%. | CAND-004 (6/7 criteria with no data) still has coverage **100%**. | Also show "x/7 criteria have data" next to coverage, or compute coverage over all criteria. |
| 2 | **Confidence is too high for thin CVs.** `evidence_directness` = 1/1 pulls the score up. | CAND-004 reaches 63, level **Medium**, though it is almost empty. | Add a floor rule: if `field_completeness` < 0.5 then level = Low. |
| 3 | **The neutral value 50 for `unknown` items adds "free" points.** | CAND-004 gets 35/70 points from empty items, total 65, close to CAND-005 (67.39), whose expertise matches the JD very closely. | Keep 50 but show the "unverified" points separately in the UI, or use `exclude_and_renormalize` for some criteria. |
| 4 | **Scores saturate at 100.** `matched` = 100, so 9 years cannot be told apart from 5 years of experience. The spec also contradicts itself: table §4.1 says `matched` = 100, but example §7 uses 93 and 92. | CAND-001 = **100/100**. If many people reach 100, only the tie-break tells them apart. | Define an 80–100 scale for `matched` by how far the threshold is exceeded, and make the spec consistent. |
| 5 | **The spec has no formula for `partially_matched`.** It only says "40–80, computed by the stage". | The pilot set `40 + 40 × ratio` itself (ratio = years / threshold, or matched skills / total), default 60 for the other criteria. | Settle a formula per `metric_type` and write it into spec 03. |
| 6 | **A fixed 15% penalty is too heavy relative to the shortfall.** | CAND-005 is only 0.6 years short on SAP but is penalized from 79.28 → 67.39, dropping below CAND-002 (who has no full-cycle experience). A real recruiter would probably rank CAND-005 higher. | Penalize by size of shortfall (e.g. 3% per 0.2 years short), or change this rule to `warning_only`. **This is exactly the kind of error that a hand-ranked reference dataset would catch.** |
| 7 | **Location weighs only 5% though it can be a knock-out factor.** | CAND-005 not moving to HCMC loses only 5 points. | If the JD requires office attendance, it should be a `mandatory_rule` rather than just a weighted criterion. |
| 8 | **A `hard_reject` rule accepts a one-sentence self-claim.** | CAND-004 is counted "S/4HANA: pass" only on the sentence "Da lam S/4HANA". | For `hard_reject` rules, require evidence with context (project, year); otherwise treat as `unknown` → warning. |

## Privacy

| # | Finding | Suggestion |
|---|---|---|
| 9 | **Graduation years remain in the version sent to the AI and reveal age** (e.g. "2012", "2017"). The spec masks date of birth but not graduation year. | Add a graduation-year generalization rule to spec 06, or drop the year and keep only the degree. |
| 10 | The Privacy Gate currently uses only regex; it does not detect names written in other forms (unaccented, abbreviated) or names of referees. | Add NER when running real data; meanwhile the recruiter previews the anonymized version. |

## What worked as specified

- **Grounding (V4):** caught a quote invented by the "AI" in CAND-004. The quote was dropped and the criterion lowered to `unknown`, as SPEC-EXPL-004 requires.
- **Hard reject does not hide the candidate:** CAND-003 is still fully shown, ranked last, with a reason (SPEC-SCORE-002).
- **Score separated from the AI:** AI output contains no score field; re-running gives identical results (T-3); changing band thresholds does not change scores (T-7).
- **PII scan of outputs too:** no name, email, or phone number leaked into folders 02, 04, 06, 07.

## Limits of this run

- Claude's output was written by hand by the pilot author following the schema; **real Claude was not called**. The next step is to run the same 5 CVs through the Claude API (or Claude in a folder) and compare with the simulated output.
- Parser data (years, location) was also entered by hand.
- The paired-candidate test (identical expertise, different identity, T-6) was not run. The engine does not read identity data, so in principle it would pass, but it was not measured.

## Re-run through the `amberx-screen` skill (2026-12-10)

Same 5 simulated CVs, same `requisition.json`, but run through the [skill](../../.claude/skills/amberx-screen/SKILL.md) instead of by hand. Before the run, the CVs were turned into several formats: DOCX with the name in the header, PDF with no name label, PDF whose name exists only in `candidates.csv`, TXT and MD. Claude extracted the profiles and wrote the assessments from the anonymised copies only. The run folder lives in `runs/` and is not committed.

**The run caught 4 engine bugs. All 4 were fixed before the results were taken:**

| # | Bug | Consequence if left |
|---|---|---|
| 11 | PDF text stores diacritics in a different Unicode form (NFD) than the quotes (NFC) | Verbatim quotes are still dropped by V4, the criterion falls to `unknown` and the score is wrong |
| 12 | In PDFs, section headings are not upper case, so the Education section never closes | Certification years, and possibly work dates, are wrongly masked as `[YEAR]` |
| 13 | The line "CURRICULUM VITAE" was guessed to be the person's name | The real name (unaccented, in a signature line) **leaked into the AI copy**, and the Privacy Gate let it through |
| 14 | Soft hyphen (U+00AD) instead of a dash | Quotes hard to match |

After the fixes, a CV whose name cannot be established is blocked (`full_name_unverified`), and signature lines are removed. An independent scan of folders 02, 04, 06, 07 found no leaked name (accented, unaccented, reversed), email or metadata. Correctly blocked cases: unapproved requisition, weights not summing to 100, an age criterion, real name in AI output, fabricated quotes, a score field.

**Against the hand-written output:**

| Candidate (pilot id) | Hand-written | Through the skill | Why it differs |
|---|---:|---:|---|
| CAND-001 | 100 | 100 | — |
| CAND-002 | 79.0 | 79.0 | — |
| CAND-005 | 67.39 | 67.39 | — |
| **CAND-004** (thin CV) | 65.0 | **68.0** | Skills are scored "partially matched" from the real keywords, instead of a fabricated quote that got dropped. The S/4HANA rule becomes `unknown` (as finding #8 suggests), so it is only a warning, with no ceiling |
| CAND-003 | 58.55 | 59 | Capped by the hard reject, as before |

| # | New finding | Suggestion |
|---|---|---|
| 15 | **An almost empty CV now ranks above a real specialist** (68.0 vs 67.39). Applying suggestion #8 without fixing #2/#3 makes the problem worse: when the evidence is `unknown`, a hard_reject rule is only a warning | Decide #2, #3 and #8 **together**, e.g. `unknown` on a `hard_reject` rule caps the score at "needs review" |

**Limit:** whoever played Claude in this run had read the original CVs and the hand-written output earlier in the same working session. So this is not a blind test. To compare assessment quality, re-run in a fresh Claude session given only the skill and the run folder.

## Formula decision (2026-12-17)

Findings #1–#8 and #15 are answered by the **default formula** `amberx-default@1` ([scoring/](../../.claude/skills/amberx-screen/scoring/README.md)). Each user confirms it on first use, or answers the questionnaire and saves their own. The pilot is now scored with the snapshot in `03-config/formula.json`.

| # | Decision |
|---|---|
| #1, #2 | Show "x/y criteria with data". A CV with data for under 50% of the criteria or under 50% of the weight is flagged **needs review** (Cần xem xét), confidence Low, score not cut |
| #3 | Keep 50 for unknown criteria, and show a score range (all unknown = 0 to = 100) |
| #4 | Matched experience: 80 at the threshold, up to +20 at twice the threshold |
| #5 | Partial: 40 + 40 × ratio |
| #6 | **No score penalty** in the default formula: a penalty rule becomes a warning, since the linked criterion already scores the shortfall |
| #7 | Guidance: if the JD requires on-site work, location is a mandatory rule |
| #8, #15 | An unverifiable hard-reject rule (e.g. a one-line self-claim) flags **needs review**; the question goes to the screening call sheet |

**Re-run** (same analysis output, only the formula changed):

| Candidate | Old formula (`spec03-v1`) | New default formula | Note |
|---|---:|---:|---|
| CAND-001 | #1 · 100 | #1 · 99.28 | No longer saturates at 100 |
| CAND-005 | #3 · 67.39 | **#2 · 79.28** | No flat 15% penalty for 0.6 years short; now above CAND-002 |
| CAND-002 | #2 · 79.0 | #3 · 75.24 (70.24–80.24) | Experience just over the threshold scores 87, not 100 |
| CAND-004 | #4 · 65.0 | #4 · 63.8 (28.8–98.8) · **needs review** | 1/7 criteria with data, confidence Low |
| CAND-003 | #5 · 58.55 | #5 · 59 | Still capped by the hard reject |

Running the pilot with `--formula spec03-v1` reproduces the old numbers exactly (checked on a copy). The default formula's numbers are starting values, **not yet** checked against how real recruiters rank (blind test D2).
