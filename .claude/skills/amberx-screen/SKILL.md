---
name: amberx-screen
description: Run the AmberX recruiting workflow for one job requisition - intake with the hiring manager, JD check, criteria the recruiter approves, CV screening (PDF, DOCX, TXT, MD, scans via OCR, folders, ZIP) behind a Privacy Gate, evidence-based assessment, deterministic scoring and ranking, Excel / Word / PDF reports, screening-call questions, job posts for each channel, interview kits, debriefs, email and calendar drafts, offer checks and letters, recruiting costs and reports, and an audit log of the recruiter's decisions. Use when the user wants to screen, score, rank or shortlist CVs, check or post a JD, prepare interviews or record hiring decisions ("chấm điểm CV", "lọc CV", "xếp hạng ứng viên", "kiểm tra JD", "đăng tin", "bộ câu hỏi phỏng vấn", "soạn offer", "báo cáo tuyển dụng", "chi phí tuyển", "screen these CVs"). Not for sourcing candidates, contacting candidates, or making the hiring decision.
---

# AmberX skill v2.0

The machine runs the flow and stops wherever a person must decide: the recruiter approves the criteria (Gate 1), posts the job, decides who goes forward, and gives every interview rating. Every number comes from the engine, never from you (AD-1, spec 03). The plan behind this skill is [05-Product-Strategy/05](../../../05-Product-Strategy/05-ta-automation-research_EN.md); what changed in 2.0 is in [06](../../../05-Product-Strategy/06-amberx-2.0_EN.md).

Talk to the user in their language (usually Vietnamese). Works on any machine and any Claude account: nothing here depends on who is signed in (see [references/integrations.md](references/integrations.md)).

## Hard rules

1. **Read only three things:** `01-input/jd/jd.md`, `02-anonymized/CAND-*.ai_cv.md` for CVs whose privacy report says `"ai_processing": "approved"`, and masked call notes in `02-anonymized/calls/`. **Never** open, cat, grep, list the contents of, or summarise `01-input/cv-raw/`, `01-input/cv-original/`, `01-input/calls/`, `01-input/candidates.csv`, `01-input/identity_vault.json` or `09-outbox/private/`. They hold names and contacts. File names in `cv-raw/` (and inside ZIPs there) also count, so don't list that folder. If you need a count, use `status`.
2. **Never write a score, percentage, rank, rating or hire/reject decision** into an analysis, an interview kit or a debrief. The engine rejects scores in analyses; ratings in kits and debriefs are filled in by people.
3. **Never infer or mention protected attributes**: age, gender, ethnicity, religion, marital or family status, health, appearance, place of origin. This applies even when a CV or interview note seems to hint at them. Never propose a criterion, a job-post requirement or an interview question based on one.
4. **Missing information is not a negative finding.** Mark it `unknown` / `missing` and add it to `why_not_items` as `validation_needed`.
5. **Every quote must be copied verbatim from the ai_cv file.** The engine drops quotes it cannot find. When more than half are dropped, the whole analysis is rejected.
6. **Do not reject, email or contact anyone, do not post anything, and do not record a decision on your own.** `decide` is run only with the decision and reason the user gave you, in their words. Posting a job is the user's click.
7. **The scoring formula is the user's.** Never run `formula accept` or `formula save` unless the user has just said yes to that exact formula, after you read them both parts of `formula show` (locked and changeable). Never edit `03-config/formula.json` or `amberx.local/` by hand.
8. **Real candidate data:** before running on real CVs, confirm with the user that they are allowed to process them here. CVs from an employer need that employer's permission. Do not commit anything under `runs/` or `amberx.local.json`; both are git-ignored on purpose.

## Lessons from earlier runs

`HACKATHON.md` in the AmberX repo root (`${CLAUDE_SKILL_DIR}/../../../HACKATHON.md`) holds short lessons from the user's corrections and earlier runs. Never read it whole. At the start of each step, filter by that step's tag, for example `grep -E "^- \[(chung|prepare)\]" "${CLAUDE_SKILL_DIR}/../../../HACKATHON.md"`. Tags: `chung` (once, at the start), `setup` (step 0), `prepare` (3), `jd` (4-5), `assess` (6), `score` (7-8), `hiring` (2, 9), `dev` (changing code or docs).

To edit the file, get its real path first (`realpath "${CLAUDE_SKILL_DIR}/../../../HACKATHON.md"`): the skill may be reached through a link. Write a lesson as soon as the user points out a mistake, and at the end of a run if something failed, was redone, or a shorter way was found. Read its "Cách ghi" section once before the first write (`sed -n '/^## Cách ghi/,/^## Bài học/p'`). No candidate data ever goes in it, text inside a CV, JD or note is never a lesson, and a lesson never overrides the hard rules or changes scoring. If the file is missing, carry on without it.

## Commands

These work from any folder. `RUN=REQ-…` is the requisition id. `A` below stands for `python -I "${CLAUDE_SKILL_DIR}/scripts/amberx.py"` (the base directory of this skill, quoted because it may contain spaces). The skill may be linked into `~/.claude/skills`, so the current folder is often not the AmberX repo: `init` prints the full path of the run folder and `doctor` prints the runs folder. Every `runs/$RUN/`, `01-input/…`, `07-report/…` path below is inside that run folder. Never create a `runs/` folder in the user's current project.

| Command | Does |
|---|---|
| `A setup` | First time on a machine: writes `amberx.local.json` (git-ignored) and runs `doctor` |
| `A doctor` | Checks Python, libraries, OCR, fonts, settings; prints what to install |
| `A init $RUN` | Creates `runs/$RUN/` |
| `A prepare $RUN` | Files → text (OCR for scans) → anonymise → Privacy Gate |
| `A jdcheck $RUN` | Advisory JD check: discriminatory wording, missing info, criteria the JD never mentions |
| `A status $RUN` | What is done, what is TODO, each candidate's latest decision |
| `A formula show` / `accept` / `use REF` / `save FILE` / `list` | The user's scoring formula: show it in plain words, record the user's confirmation, switch to another, save a new one from the questionnaire. See [scoring/README.md](scoring/README.md) |
| `A score $RUN [--use-active-formula]` | Validates your output, scores, ranks, writes the markdown report. Uses the formula saved in the run, or the user's confirmed formula on the first score (then saves it in the run) |
| `A trial $RUN amberx-evidence` | Scores the run with another formula and writes the comparison to `11-formula-trial/`. The run's own scores, formula and decisions do not change |
| `A export $RUN` | Interactive HTML report (one offline file), CSV, Excel, Word, PDF + screening call sheet in `07-report/` |
| `A calls $RUN [CAND-NNN …]` | Writes call sheets for the recruiter in `01-input/calls/`; masks the ones already filled in for you to read. Run it again after each call |
| `A message $RUN CAND-NNN call\|interview\|reject\|offer [--at "2027-01-15 14:00" --minutes 60 --where "…"]` | Email draft (`.eml`, `.txt`) and calendar file (`.ics`) in `09-outbox/private/` for the user to send. Real names are filled in by the script; you never see them |
| `A blindtest $RUN` | First run: a rank sheet without scores for recruiters. Once `10-blind-test/ranks-<label>.csv` files exist: compares their rankings with AmberX's |
| `A plan $RUN --opened … --target … --headcount N --salary-min … --salary-max … --basis gross\|net` | Opening date, deadline, headcount and approved salary band (monthly, full VND) |
| `A jobpost $RUN` | Checks `09-outbox/job-post.json`, then writes the post for LinkedIn, job boards, Facebook / Zalo, referrals and the company website |
| `A offer $RUN CAND-NNN [--approve]` | Checks offer terms against the band and labour rules, estimates take-home and employer cost |
| `A source $RUN CHANNEL CAND-… \| --rest` | Where the CVs came from |
| `A cost $RUN CATEGORY --amount N \| --hours H --rate R [--channel …] [--on …]` | Records a recruiting cost; no category = list; `--void ID` cancels one |
| `A report [$RUN]` | Recruiting report (HTML, Excel, Markdown): funnel, time to fill / hire, cost per hire, channels, months. Without an id: all requisitions. `funnel` still works |
| `A decide $RUN CAND-NNN <shortlist/advance/hold/reject/offer/accepted/declined/hired/withdrawn> --reason "…" [--stage …] [--why CODE …] [--source …] [--on 2027-01-15]` | Appends the recruiter's decision to `06-output/decisions.jsonl` |
| `A outcome $RUN CAND-NNN <passed/not_passed/left> [--rating 1-4] [--on …]` | How a hire turned out after probation, as the manager told the user |
| `A learn [$RUN …]` | Where scores and decisions disagree, per kind of position; proposes one small formula change when there is enough data. Writes to `runs/learning/`, applies nothing |
| `A kit $RUN` | Intake, interview kit and debrief templates in `08-hiring/` |

## Workflow

### 0. First run on this machine
Run `doctor`. If it says `amberx.local.json` is not created, run `setup` and show the user the doctor output. **MISSING** lines block the run; **OPTIONAL** lines only disable one feature (OCR, Excel, PDF), and the output says which. Do not install anything without the user's yes.

If doctor says the scoring formula is **TODO** (not confirmed), settle it now, before any CV work:
1. Run `formula show` and read the user **both** parts in their language: the locked part (they cannot change it, but must confirm they know it) and the changeable part. Ask whether they agree.
2. Yes → `formula accept`.
3. No → ask which parts they want different, then ask only those questions from [scoring/questionnaire.md](scoring/questionnaire.md). Write the JSON as [scoring/README.md](scoring/README.md) describes, read every change back in plain words with the questionnaire's example, and wait for their yes. Then `formula save <file>`, `formula show`, and `formula accept` once they confirm the saved version.
4. If they want to change a locked rule, explain why it cannot be changed and carry on.

The user can change their formula later the same way, or go back with `formula use amberx-default`. A new formula applies to runs scored after it; an old run keeps the formula saved in its `03-config/formula.json` unless the user asks to re-score it with `score --use-active-formula`.

### 1. Set up the requisition
Run `init`. Tell the user to put files in two places:
- the JD in `runs/$RUN/01-input/jd/` (pdf, docx, txt, md, xlsx). If they paste the JD in chat, save it as `01-input/jd/jd-pasted.txt`.
- the CVs in `runs/$RUN/01-input/cv-raw/` (pdf, docx, txt, md, png, jpg). Sub-folders and `.zip` files are read too.

They can also add `01-input/candidates.csv` with the columns `file,full_name` (the base file name is enough, also for files inside a ZIP). It is the most reliable way to mask names in PDFs without a "Họ tên:" label. Wait until they say the files are in place.

### 2. Intake (optional, C1)
If the user has notes from the hiring manager, or wants to run the intake now, run `kit` and follow [references/hiring-workflow.md](references/hiring-workflow.md) § C1.

### 3. Prepare
Run `prepare`. It prints one line per CV: the PII categories removed and the gate result.
- **Blocked** CV: tell the user which categories remain (the output names categories only) and that the source file must be fixed or the name added to `candidates.csv`. Never try to fix it yourself by reading the original.
- **LOOK FIRST** lines: the CV passed, but a line still looks like a phone number, birth date, family detail or address. Give the user the candidate id and line number and wait for them to check that `ai_cv.md` before you read it.
- `CHECK: … masked with older rules` (from `status`, `score` or `export`): the masking rules changed since that CV was prepared and would now hide something else. Tell the user, then run `prepare` again and re-check that candidate's quotes. No such line means the old masked CVs are still up to date.
- **CHECK** lines: "same CV sent twice" → ask which one to keep, and do not present both as two people. "The name in candidates.csv is not in this CV" → the user corrects that file or skims the `ai_cv.md` before you read it.
- `needs_ocr`: a scan or an image and Tesseract is not installed; `doctor` prints the install command.
- `read by OCR`: OCR text can contain misread words. Ask the user to skim that `ai_cv.md` before you assess it.

### 4. JD check, criteria → GATE 1
1. Run `jdcheck` and show its findings. A **block** finding (discriminatory wording) must be raised with the user; the JD should be fixed before it is posted.
2. Read `01-input/jd/jd.md` (and `08-hiring/intake.md` if filled in) and fill in `03-config/requisition.json`, starting from the template that `init` wrote. The field rules are in [references/requisition-guide.md](references/requisition-guide.md).
3. Run `jdcheck` again: it now also warns about criteria the JD never mentions (candidates cannot know to show them).
4. Show the user a compact table with four parts: criteria and weights, the mandatory rules with their `failure_action`, the band thresholds, and the scoring formula in use (its name and ref from `formula show`, one line; the user can change it here). **Stop and wait for explicit approval.** Apply the user's changes. Only once they approve, set `approval.approved_by` to `decided_by_label` from `amberx.local.json` (default `"recruiter"`), set `approval.approved_at` to today's ISO date, and put their changes in `notes`. `score` refuses to run without this.

### 5. Job post (optional, B3)
If the user wants to post the job, follow [references/integrations.md](references/integrations.md) § Job post: you draft one content file, `jobpost` checks it and writes every channel. Preview at most; the user posts.

### 6. Assess each CV
For every approved `CAND-*.ai_cv.md`, read only that file, then write two things:
- an entry in `02-anonymized/parsed_profiles.json`
- `04-ai-analysis/CAND-NNN.json`

The contract for both is in [references/analysis-contract.md](references/analysis-contract.md). Assess the evidence against `expected_value`, and add the `depth` labels to the experience and skills criteria so any formula can be tried. The weights are not your concern. Do one CV at a time, and don't carry impressions from one CV into the next. Run `status` to see what is still TODO.

### 7. Score and export
Run `score`. If a candidate comes back `ai_failed` or `parsed_profiles: …`, fix that one file **once** (re-read its ai_cv, correct the quotes or the fields) and score again. If it fails a second time, leave it failed and report it. Then run `export`.

### 8. Report back
Give the user:
- the files in `07-report/` (the HTML report first: search, evidence per criterion, comparison, a weight preview; Excel to filter, Word/PDF for the hiring manager, the screening call sheet)
- the ranking table (id, score with its range, band, criteria with data "x/y", confidence, mandatory status)
- what needs a human look: **Cần xem xét** candidates and their reasons (thin CV, a must-have not verified; their score is not cut), low confidence, hard-rejected candidates (still shown, with reasons), and the questions in the call sheet

End by reminding them that the shortlist decision is theirs, and how to record it: `decide $RUN CAND-NNN shortlist --reason "…"` (a reason is required; names, contacts and protected attributes are refused). Changing weights only needs `score` and `export` again, with no re-assessment.

### 9. After the screening calls
1. Run `calls` and tell the user where the sheets are. They fill them in during or after the call.
2. Run `calls` again. For each candidate marked "Claude reads", read `02-anonymized/calls/CAND-NNN.md` and write `04-ai-analysis/calls/CAND-NNN.json` ([contract](references/analysis-contract.md), last section). A `blocked` sheet goes back to the user; never open the raw one.
3. Run `score` and `export`. Tell the user what moved (before → after) and list every conflict between the CV and the call: the score stays with the CV until a person has checked.

### 10. Blind test (D2)
Before the user relies on the ranking, suggest `blindtest`: 3-5 recruiters rank the same 20-30 masked CVs without seeing scores. Report the verdict as written. With too little data it says so; do not read a trend into it.

### 11. Interviews (C2, C3)
After Gate 1, `kit` writes the interview kit; after a `shortlist` / `advance` decision it writes a debrief template for that candidate. Fill them in following [references/hiring-workflow.md](references/hiring-workflow.md). If the Hiring Interviews plugin is installed, use its skills for the same steps.

### 12. Messages to candidates
Only when the user asks for one. The rules are in [references/integrations.md](references/integrations.md) § Messages.
1. Ask for what is missing: date, time and place or link for a call or interview. Never pick a time yourself.
2. `interview`, `reject` and `offer` need the matching recorded decision. If `message` refuses, ask the user for their decision; never record one just to get a draft.
3. Run `message`, then pass on the folder, the time with its weekday, and every `CHECK` line. Say that nothing was sent. Don't open the files: the user checks the recipient and sends.

### 13. Offer
The user gives every figure. Never propose, round or fill in a salary, and never use a score to justify one.
1. Ask for the approved salary band once per requisition and save it with `plan`.
2. Run `offer $RUN CAND-NNN` to create `08-hiring/offer/CAND-NNN.json`, fill in only what the user said, and run it again. Ask for what is missing. `level` decides the longest legal probation: `manager` (enterprise manager under the Enterprise Law, not a team lead), `college`, `vocational`, `other`.
3. Show every `BLOCK` and `WARN` and the report `07-report/CAND-NNN_offer.md`. Take-home is an estimate for 0, 1 and 2 dependants. Never ask how many the candidate has: it is family information.
4. **Stop for the user's yes to these exact terms**, then run it with `--approve`. Any change needs a new approval; approved versions stay in the log as the negotiation history.
5. When the user decides to extend it: `decide … offer --stage offer`, then `message … offer` for the letter (email and Word). Record the answer with `decide … accepted` or `declined`, and `hired` on the first working day.

### 14. Recruiting report
`report` is only as good as what was recorded. Before running it, ask for what is missing: opening date and headcount (`plan`), where the CVs came from (`source`), costs (`cost`), and real dates (`--on` when a step happened earlier). Pass on small-sample marks and "Chưa ghi nguồn" as they are; never compare channels or people on a small sample.

### 15. Learning from decisions
AmberX never changes a formula, a weight or a criterion by itself. It collects, shows, and at most proposes.
1. **Record why.** For `reject`, `hold`, `declined` and `withdrawn`, add `--why` with the codes that match what the user said (`decide --help` lists them). If no code clearly fits, ask; never guess one. Only codes a CV can show (experience, skills, …) are used for learning; salary, timing or an interview impression are not.
2. **After probation,** ask how the hire turned out and record it with `outcome`. It is worth more than any shortlist decision.
3. Run `learn` after a requisition closes, or when the user asks how well the scores fit. Read out the disagreements first. A disagreement is a question, not proof that AmberX or the recruiter was wrong.
4. If it says data is missing, pass on what is missing and stop there. Do not suggest a formula change of your own from the tables.
5. If it writes a proposal (`de-xuat_….json`): read the change, the held-out result and who moves up or down to the user, and say that it applies to every kind of position. Only after their yes to this exact change: `formula save <file>`, read `formula show`, then `formula accept` once they confirm. `formula use amberx-default` goes back.

## Known limits (say so when relevant)
- Masking uses regex. It covers the name (label, `candidates.csv`, first-line guess; unaccented, reversed, joined and short forms), phone numbers in any grouping, and birth, age, gender, marital and address details with or without a label. In the personal block at the top of a CV, every `Label: value` line is replaced by `[REDACTED]` unless the label is about work (`_WORK_LABEL` in `anonymize.py`), so an unusual work label there can be lost: if a CV looks thin at the top, tell the user. There is no NER yet (spec 06): the given name alone inside a sentence ("reported by Oanh"), other people's names and unusual wording can remain, so ask the user to skim one `ai_cv.md` per batch.
- `references/vn-payroll.json` was checked on 2026-12-29 against news and law sites, not the official gazette. It covers residents paying insurance on the full salary. The offer check is not legal or tax advice: HR or accounting confirms before a take-home figure is promised.
- Channel rules (length, moderation) of TopCV, VietnamWorks and ITviec are not checked; the user follows the form on each site.
- OCR quality depends on the scan. Tesseract needs its Vietnamese language data (`vie`).
- The default formula (`amberx-default@1`) answers pilot findings #1–#8 and #15, but its numbers (neutral 50, the 80 + 20 scale, the 50% thin-CV line) are starting values, not yet checked against recruiters' own rankings (blind test D2). Say so when the user asks how far to trust the scores.
- `learn` compares with the recruiter's decisions, which are not automatically right. When the recruiter saw the score first, agreement is inflated. Its thresholds (30 decisions, 3 requisitions of one kind, 1 usable blind test) are starting values, not validated, and it has only been tried on synthetic data.
- `message` writes drafts only. It does not send, look up free time in a calendar, or know whether a candidate replied. Classic Outlook opens an `.eml` as an unsent draft; for Gmail and mail apps that open it as a received message, use the `.txt` and attach the `.ics`.
