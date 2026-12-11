# 06 — AmberX 2.0: scope and what was built

**Date:** 2026-12-11 · **Vietnamese version:** [06-amberx-2.0.md](06-amberx-2.0.md) · **Based on:** [05 — TA automation research](05-ta-automation-research_EN.md)

## 1. Goal

AmberX 2.0 is the `amberx-screen` skill extended from phase 1. Two goals:
1. Run on **a different machine, Claude account, LinkedIn and email** with no changes.
2. Cover the work around scoring that needs no database: report export, JD check, job post draft, screening questions, decision log, intake, interview kit, debrief.

## 2. Built

| # | Item | How | Command / file |
|---|---|---|---|
| A1 | Merged code, a fresh clone works on another machine | The skill lives in the repo, with no absolute paths or account details | `.claude/skills/amberx-screen/` |
| A2 | Connectors called by function | The skill names a function (job posting, email, calendar); Claude looks for a connected tool that offers it | [integrations.md](../.claude/skills/amberx-screen/references/integrations.md) |
| A3 | Files when no connector is connected | The job post is written to `09-outbox/job-post.md` | same |
| A4 | Per-machine settings | `amberx.local.json` at the repo root, git-ignored: company name, office, signature, time zone, connector modes, Tesseract path | `setup` |
| A5 | Machine check | Reports what is missing and the install command for Windows, macOS, Linux | `doctor`, [INSTALL_EN.md](../.claude/skills/amberx-screen/INSTALL_EN.md) |
| B1 | More input types | Scanned CVs and images (OCR with Tesseract), sub-folders, ZIP files (read in memory, `..` paths refused, size limits), JD as XLSX or pasted text | `prepare` |
| B2 | Report export | CSV, Excel (4 sheets, with filters), Word, PDF; `CAND-…` ids only; formula injection into cells blocked | `export` |
| B3 | JD Check and job post | Flags discriminatory wording (age, gender, appearance, marital status, household registration, health…), no work mode, no salary, too many requirements, criteria the JD never mentions. LinkedIn post: preview only, the user posts | `jdcheck`, `09-outbox/` |
| B4 | Screening call sheet | Built from `why_not_items`, mandatory rules still `unknown`, criteria with no information. No AI call | `export` |
| B5 | Decision log | Append-only: decision, stage, reason, source, region, score at decision time. Refuses reasons that contain a real name, email, phone number or a protected attribute | `decide`, `06-output/decisions.jsonl` |
| C1–C3 | Intake, interview kit, debrief | Templates built from the approved criteria; Claude fills them in; interviewers give the ratings. Uses the Hiring Interviews plugin when installed | `kit`, [hiring-workflow.md](../.claude/skills/amberx-screen/references/hiring-workflow.md) |

The data recorded in B5 feeds the 3.0 reports (region, source, funnel), so months of data will already exist when 3.0 starts.

## 3. Tested (simulated data)

- Pilot `07-Pilot-Test-Run` re-run: every output file byte-identical.
- Test set `REQ-TEST-001`: anonymised CVs and ranking identical to before the upgrade.
- Export: Word, Excel and PDF open; the PDF shows Vietnamese correctly; a scan of 11 output files finds no real name or email.
- Decision log: refuses each bad reason tried (age, email, real name with and without diacritics, too short, unknown candidate id, gender + marital status).
- JD Check: a sample JD with discriminatory wording is caught in all 6 groups; a clean JD with "Việt Nam", "miền Nam", "năm kinh nghiệm" raises no false alarm.
- Input: ZIP (including folders inside it), sub-folders, broken ZIP, nested ZIP, `..` paths, scanned PDF, image, XLSX JD; candidate ids stay stable on re-run.
- Fresh clone into an empty folder: `setup`, `doctor` and the pilot run.

## 4. Not verified

- **Real OCR:** Tesseract is not installed on the build machine. Page rendering was checked; text recognition must be run on a machine that has it.
- **Other accounts:** not tried with another Claude or LinkedIn account. The skill does not depend on the account, but a real run is needed to confirm.
- **Assessment quality:** still no blind test (D2).

## 5. Not in 2.0

| Item | Why |
|---|---|
| Interview invitations, rejection letters, scheduling (C4, C5) | Spec 00 §4.2 keeps them out of scope; decision pending |
| Settle the scoring formula (D1: findings #2, #3, #8, #15) | The user's decision; **do not use scores on real candidates before it is made** |
| Legal advice (D3) | Required before using real CVs |
| Database, dashboards, talent pool search, offers | 3.0, needs accumulated data |
