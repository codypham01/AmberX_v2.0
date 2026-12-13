# 07 — TA work research survey

**Date:** 2026-12-11 · **Vietnamese version:** [07-ta-research-survey.md](07-ta-research-survey.md) · **Script that builds the Google Form:** [07-ta-research-survey.gs](07-ta-research-survey.gs)

## Purpose

Test the assumptions in [05 — TA automation research](05-ta-automation-research_EN.md) and [06 — AmberX 2.0](06-amberx-2.0_EN.md) against answers from real recruiters: which tasks take time, how far TA wants a machine to go, which criteria matter in screening and scoring, how interviews run today, and what TA needs before trusting machine scores.

## Building the form

1. Open <https://script.google.com>, choose **New project**, paste the whole of [07-ta-research-survey.gs](07-ta-research-survey.gs), save.
2. Select the `createSurvey` function, press **Run**, and allow the permissions Google asks for (create a form, create the response spreadsheet).
3. Open **Executions** or **Logs** for the respondent link, the edit link and the response sheet link.
4. Open the edit link, review once, and press **Send** to get the share link.

Each run creates a new form, so run it once.

## Principles

- Anonymous: the form does not collect email (`setCollectEmail(false)`) and asks for no name, company name or contact details.
- The first question asks for consent; "I do not agree" ends the survey.
- No questions about specific candidates. The question on discriminatory requests offers "Prefer not to say".
- Results are used in aggregate only. Free-text answers may contain names by accident: read and remove them before analysing or sharing.
- 25 questions, about 6–8 minutes. Every free-text question is optional.

The form itself is in Vietnamese; the questions below are an English translation.

## Questions

**Survey: TA work and the criteria used in sourcing, screening, scoring and interviewing**

> This survey looks at the daily work of recruiters (TA) and the criteria you use when sourcing, screening CVs, scoring and interviewing. The results are used to design a tool that supports TA.
> 
> • Anonymous: the form does not collect your email or name.
> • Do not write any candidate's name, any company name or anyone's personal details in your answers.
> • Results are only used in aggregate.
> • Time: about 6–8 minutes. Questions without * can be skipped.

**0.** Do you agree to take part in this anonymous survey and allow your answers to be used in aggregate? *  (single choice)
- I agree
- I do not agree (ends the survey)

### 1. About you

_General, non-identifying information._

**1.** Your current role *  (single choice, + "Other")
- In-house TA / Recruiter
- TA Lead / TA Manager
- Agency / Headhunter
- HR Generalist / HRBP who also recruits
- Hiring manager

**2.** Years of recruiting experience *  (single choice)
- Under 1 year
- 1–3 years
- 3–5 years
- 5–10 years
- Over 10 years

**3.** Industry *  (single choice, + "Other")
- IT / software
- Banking / finance / insurance
- Manufacturing
- Retail / FMCG
- Energy / utilities
- Consulting / professional services
- Logistics

**4.** How do you track candidates? *  (single choice, + "Other")
- Excel / Google Sheets
- Email and folders
- An ATS
- Don't know

### 2. Time and tasks

**5.** Roughly how much time per week do you spend on each task? *  (grid)
- Rows: Sourcing candidates; Reading and screening CVs; Screening calls; Scheduling interviews; Interviewing; Collecting and summarising feedback; Offer and negotiation; Reporting, updating figures; Candidate communication (email, messages)
- Columns: Almost none; Under 2 h; 2–5 h; 5–10 h; Over 10 h

**6.** The 3 tasks that cost you the most effort or feel most wasteful (up to 3) *  (multiple choice, up to 3)
- Sourcing candidates
- Reading and screening CVs
- Screening calls
- Scheduling interviews
- Interviewing
- Collecting and summarising feedback
- Offer and negotiation
- Reporting, updating figures
- Candidate communication (email, messages)

**7.** How much would you like a machine to help with each task? *  (grid)
- Rows: Sourcing candidates; Reading and screening CVs; Screening calls; Scheduling interviews; Interviewing; Collecting and summarising feedback; Offer and negotiation; Reporting, updating figures; Candidate communication (email, messages)
- Columns: Keep it manual; Machine drafts, I edit; Machine does it, I approve; Fully automatic

### 3. Sourcing and receiving CVs

**8.** Which channels do you use to get CVs? *  (multiple choice, + "Other")
- LinkedIn
- TopCV
- VietnamWorks
- ITviec
- CareerViet
- Facebook / Zalo groups
- Employee referral
- Headhunter / agency
- Company careers page
- Past candidate pool
- Universities, job fairs

**9.** Which channel gives the best-quality candidates? *  (single choice, + "Other")
- LinkedIn
- TopCV
- VietnamWorks
- ITviec
- CareerViet
- Facebook / Zalo groups
- Employee referral
- Headhunter / agency
- Company careers page
- Past candidate pool
- Universities, job fairs

**10.** In what form do CVs reach you? *  (multiple choice)
- PDF file
- Word file
- Photo / scan
- Profile on a job board or LinkedIn (no file)
- Text in an email
- Excel list

### 4. Screening CVs

**11.** On average, how many CVs do you receive per role? *  (single choice)
- Under 20
- 20–50
- 50–100
- 100–300
- Over 300

**12.** In the first pass, how long do you spend on one CV? *  (single choice)
- Under 30 s
- 30 s – 1 min
- 1–3 min
- 3–5 min
- Over 5 min

**13.** When scanning a CV, what do you look at first? (up to 5) *  (multiple choice, up to 5)
- Current job title
- Years of experience
- Past employers
- Skills and tools
- Specific projects and results
- Industry
- Education, school
- Certifications
- Languages
- Location
- Time spent at each employer
- Expected salary

**14.** When a CV does not mention a requirement, what do you usually do? *  (single choice)
- Drop it
- Rate it lower but keep it
- Keep it and ask in the screening call
- Depends on the role

### 5. Scoring criteria

**15.** How important is each factor when you assess a CV? *  (grid)
- Rows: Years of relevant experience; Technical / functional skills; Same-industry experience; Projects, measurable results; Certifications; Degree, school; Languages; Where they live / can work; Stability (time at each employer); Past employers' brand; Expected salary; Notice period / availability
- Columns: Not important; Slightly; Moderately; Important; Very important

**16.** Do you use a weighted scorecard? *  (single choice)
- No, I judge by feel
- A list of criteria, no weights
- Criteria with weights
- Yes, scored per criterion in the ATS

**17.** If a machine scored CVs and explained each criterion with quotes from the CV, how much would you trust the score? *  (1–5 scale)
- 1 = No trust … 5 = Full trust

**18.** What would you need before using machine scores? *  (multiple choice)
- See the reason for each criterion
- Verbatim quotes from the CV
- Edit criteria and weights myself
- Same result when re-run
- The machine never rejects anyone by itself
- CVs anonymised before going to AI
- Approved by the company / legal
- I would not use machine scores

### 6. Interviews

**19.** How are interview questions prepared? *  (single choice)
- Each interviewer asks their own
- A suggested question list
- A standard set for every candidate in the role
- Standard questions with a rating scale

**20.** Biggest problems in the interview stage (up to 3) *  (multiple choice, up to 3, + "Other")
- Hard to schedule
- Judging by gut feeling
- Slow or missing feedback
- Interviewers disagree
- Irrelevant or sensitive questions
- Candidates drop out

### 7. Fairness and data

_Answers are anonymous. You may choose "Prefer not to say"._

**21.** Have you been asked to filter candidates by age, gender, appearance or place of origin? *  (single choice)
- Never
- Rarely
- Sometimes
- Often
- Prefer not to say

**22.** Does your company have a rule on putting CVs into AI tools? *  (single choice)
- Yes, forbidden
- Yes, approved tools only
- No rule
- Don't know

### 8. Tools and wishes

**23.** If there were a support tool, the 3 features you need most (up to 3) *  (multiple choice, up to 3)
- Explained CV scoring and ranking
- Anonymising CVs
- JD check
- Per-candidate screening questions
- Interview question kits
- Summarising interview feedback
- Recruiting reports (funnel, source, region)
- Interview scheduling
- Drafting candidate emails

**24.** What would stop you from using such a tool?  (free text)

_* = required._
