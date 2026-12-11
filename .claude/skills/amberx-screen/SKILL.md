---
name: amberx-screen
description: Run the AmberX CV screening pipeline end to end for one job requisition - read CV and JD files (PDF, DOCX, TXT, MD), anonymise them behind a Privacy Gate, draft scoring criteria from the JD for the recruiter to approve, assess each anonymised CV against the criteria with quoted evidence, then score, rank and write an explainable report with the deterministic engine. Use when the user wants to screen, score, rank or shortlist candidates / CVs for a role ("chấm điểm CV", "lọc CV", "xếp hạng ứng viên", "screen these CVs"). Not for sourcing candidates, contacting candidates, or making the hiring decision.
---

# AmberX screening skill

This skill is phase 1 of [05-Product-Strategy/05](../../../05-Product-Strategy/05-ta-automation-research_EN.md). The machine runs the whole flow and stops at two human gates: (1) the recruiter approves the criteria, (2) the recruiter decides who goes forward. Every number comes from the engine, never from you (AD-1, spec 03).

Talk to the user in their language (usually Vietnamese).

## Hard rules

1. **Read only two kinds of candidate content:** `01-input/jd/jd.md`, and `02-anonymized/CAND-*.ai_cv.md` for CVs whose privacy report says `"ai_processing": "approved"`. **Never** open, cat, grep, list the contents of, or summarise `01-input/cv-raw/`, `01-input/cv-original/`, `01-input/candidates.csv` or `01-input/identity_vault.json`. They hold names and contacts. File names in `cv-raw/` also count, so don't list that folder. If you need a count, use `status`.
2. **Never write a score, percentage, rank or hire/reject decision** into an analysis. The engine rejects them.
3. **Never infer or mention protected attributes**: age, gender, ethnicity, religion, marital or family status, health, appearance, place of origin. This applies even when a CV seems to hint at them. Never propose a criterion based on one (the engine refuses those).
4. **Missing information is not a negative finding.** Mark it `unknown` / `missing` and add it to `why_not_items` as `validation_needed`.
5. **Every quote must be copied verbatim from the ai_cv file.** The engine drops quotes it cannot find. When more than half are dropped, the whole analysis is rejected.
6. **Do not reject, email or contact anyone, and do not mark anyone as shortlisted.** The report is decision support. The recruiter decides.
7. **Real candidate data:** before running on real CVs, confirm with the user that they are allowed to process them here. CVs from an employer need that employer's permission. Do not commit anything under `runs/`; it is git-ignored on purpose.

## Commands

All from the repo root. `RUN=REQ-…` is the requisition id.

```
python -I .claude/skills/amberx-screen/scripts/amberx.py init    $RUN
python -I .claude/skills/amberx-screen/scripts/amberx.py prepare $RUN
python -I .claude/skills/amberx-screen/scripts/amberx.py status  $RUN
python -I .claude/skills/amberx-screen/scripts/amberx.py score   $RUN
```

The run folder is `runs/$RUN/`. It has the same layout as `07-Pilot-Test-Run/`.

## Workflow

### 1. Set up
Run `init`. Tell the user to put files in two places:
- the JD file in `runs/$RUN/01-input/jd/`
- the CV files in `runs/$RUN/01-input/cv-raw/` (pdf, docx, txt, md)

They can also add `01-input/candidates.csv` with the columns `file,full_name`. That file gives each CV's name to the anonymiser, which is the most reliable way to mask names in PDFs without a "Họ tên:" label. Wait until they say the files are in place.

### 2. Prepare
Run `prepare`. It prints one line per CV: the PII categories removed and the gate result. For a **blocked** CV, tell the user which categories remain (the output names categories only) and that the source file must be fixed or the name added to `candidates.csv`. Never try to fix it yourself by reading the original. `no_text_layer` means the PDF is a scan; OCR is not supported yet.

### 3. Draft the criteria → GATE 1
Read `01-input/jd/jd.md` and fill in `03-config/requisition.json`, starting from the template that `init` wrote. The field rules are in [references/requisition-guide.md](references/requisition-guide.md). Then show the user a compact table with four parts: criteria and weights, the mandatory rules with their `failure_action`, the band thresholds, and the two open formula issues listed in the guide. **Stop and wait for explicit approval.** Apply the user's changes. Only once they approve, set `approval.approved_by` to `"recruiter"`, set `approval.approved_at` to today's ISO date, and put their changes in `notes`. `score` refuses to run without this.

### 4. Assess each CV
For every approved `CAND-*.ai_cv.md`, read only that file, then write two things:
- an entry in `02-anonymized/parsed_profiles.json`
- `04-ai-analysis/CAND-NNN.json`

The contract for both is in [references/analysis-contract.md](references/analysis-contract.md). Assess the evidence against `expected_value`. The weights are not your concern. Do one CV at a time, and don't carry impressions from one CV into the next. Run `status` to see what is still TODO.

### 5. Score
Run `score`. If a candidate comes back `ai_failed` or `parsed_profiles: …`, fix that one file **once** (re-read its ai_cv, correct the quotes or the fields) and score again. If it fails a second time, leave it failed and report it.

### 6. Report back
Give the user:
- the path to the report in `07-report/`
- the ranking table (id, score, band, confidence, mandatory status)
- what needs a human look: low confidence, many `unknown` criteria, hard-rejected candidates (still shown, with reasons), and the `why_not_items` to verify in a screening call

End by reminding them that the shortlist decision is theirs. Mention that changing weights only needs `score` again, with no re-assessment.

## Known limits (say so when relevant)
- Name masking uses regex. It covers the name label, `candidates.csv` and a first-line guess, plus unaccented and reversed forms of the name. There is no NER yet (spec 06), so ask the user to skim one `ai_cv.md` per batch.
- The 8 formula issues in `07-Pilot-Test-Run/07-report/REQ-2026-001_findings_EN.md` are not decided yet. The scores follow the current spec 03 formula.
