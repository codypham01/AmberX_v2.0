# Around the screening: intake, interview kit, debrief (C1-C3)

`amberx.py kit $RUN` creates the templates in `runs/$RUN/08-hiring/` (it never overwrites a file). You fill them in. People give every rating and make every decision.

If the **Hiring Interviews** plugin is installed (skills `map-role-requirements`, `build-structured-interview`, `prepare-interview-debrief`), use its skill for the step and write the result into the same file. If it is not installed, follow the steps below. Either way the output lands in the same place, so the rest of the flow does not care which one ran.

## C1 Intake (before Gate 1)

1. `kit` writes `08-hiring/intake.md` (exists before the requisition is approved).
2. Ask the user the questions in the table, or read the notes they paste from the hiring manager meeting. Fill in the table. No candidate names.
3. Separate **must have** (cannot do the job without it) from **preferred**. Push back on a must-have that is really a preference: an over-long must-have list cuts the candidate pool (JD Check warns at more than 10).
4. Anything in the "not allowed as a criterion" row is refused, even if the hiring manager asks.
5. Then draft `requisition.json` from the intake and the JD, and stop at Gate 1 as usual.

## C2 Interview kit (after Gate 1)

1. `kit` writes `08-hiring/interview-kit.md` with one section per approved criterion and its expected value.
2. Replace each `TODO`: two or three behavioural or situational questions per criterion, and what evidence looks like at levels 1-4. The same questions for every candidate.
3. Ask nothing about age, gender, marital or family status, health, religion, ethnicity or place of origin.
4. Per-candidate follow-ups are already in `07-report/<REQ>_screening-call-sheet.md` (from `export`). Do not mix them into the shared kit.

## C3 Debrief (after interviews)

1. After the user records `decide … shortlist` (or `advance`), `kit` creates `08-hiring/debrief/CAND-NNN.md`.
2. The user pastes the interviewers' notes, with names replaced by the CAND id. If a note contains a candidate name, contact or a protected attribute, tell the user and do not use that part.
3. Match each note to a criterion, quote it, and fill "still missing" where no evidence exists. Missing evidence is not a failure.
4. List disagreements between interviewers as they are. Do not resolve them and do not fill in the rating column.
5. The hiring decision is recorded by the user with `decide`.
