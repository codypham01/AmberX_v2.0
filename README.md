# AmberX 2.0

**A recruiting assistant that runs in Claude Code: it reads anonymised CVs, scores them with quoted evidence, and drafts the work from JD to offer.**
The recruiter approves the criteria and makes every decision. AmberX never rejects anyone by itself, and never sends or posts anything.

[Tiếng Việt](README_VI.md) · [Install](.claude/skills/amberx-screen/INSTALL_EN.md) · [What is in 2.0](05-Product-Strategy/06-amberx-2.0_EN.md) · [The full workflow](.claude/skills/amberx-screen/SKILL.md)

> [!IMPORTANT]
> It has only run on simulated data. Do not use it on real candidates before a blind test with recruiters and legal advice.

## Get started

```
git clone https://github.com/codypham01/AmberX_v2.0.git
cd AmberX_v2.0
pip install -r .claude/skills/amberx-screen/requirements.txt
python -I .claude/skills/amberx-screen/scripts/amberx.py setup
```

Open this folder in Claude Code and say what you need, for example "screen these CVs for the Senior SAP Consultant role". Claude runs the commands and stops to ask wherever your approval is needed.

## What it does

| Step | You say | You get |
|---|---|---|
| Open the role | "intake with the hiring manager", "check this JD" | Intake questions, warnings on discriminatory wording and missing facts |
| Post the job | "write the job post" | Five versions: LinkedIn, job boards, social media, referrals, careers page |
| Screen | "screen these CVs" | Anonymised CVs scored on criteria you approved, with a quote behind each score |
| Read the results | "export the report" | An HTML page that opens offline, Excel, Word, PDF, CSV |
| Phone screen | "prepare the call sheets" | Questions for each person; call notes feed back into the score |
| Interview | "interview kit" | Questions by criterion, scorecards, a debrief template |
| Offer | "draft an offer" | Checks against the salary band and the law, take-home estimate, Word letter |
| Contact | "draft the interview invitation" | An email draft and a calendar file for you to send |
| Report | "recruiting report", "hiring costs" | Funnel, time to fill, cost per hire, results by channel |
| Learn | "do the scores match my decisions?" | Where scores and your decisions disagree; one small formula change to approve once there is enough data |

## Principles

- **Private:** names, contacts and sensitive details are masked before Claude reads anything. Reports hold only `CAND-…` ids.
- **Evidence:** every assessment needs a word-for-word quote from the CV. If the quote is not there, the criterion becomes "unknown".
- **A formula computes the score**, not Claude. The same input gives the same result.
- **People decide:** criteria, formula, offers and decisions all need your approval and are logged.

## In this repo

| Folder | Holds |
|---|---|
| [`.claude/skills/amberx-screen`](.claude/skills/amberx-screen/SKILL.md) | The part that runs: workflow, code, formula, tests |
| [`01-User-Requirements`](01-User-Requirements) · [`02-BA-Specification`](02-BA-Specification) · [`03-Workflows`](03-Workflows) | Product requirements, specification and workflows |
| [`04-User-Guide`](04-User-Guide) | User guides by role |
| [`05-Product-Strategy`](05-Product-Strategy/README.md) | Why this scope, research and survey |
| [`06-Database-Reference`](06-Database-Reference/README.md) | Database options for a later stage |
| [`07-Pilot-Test-Run`](07-Pilot-Test-Run/README_EN.md) | One full run on simulated data |

Real run data stays in `runs/`, which is not in Git.
