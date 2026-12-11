# 05 — Research: how far can a TA's whole job be automated

> Vietnamese version: [05-ta-automation-research.md](05-ta-automation-research.md). Both versions carry the same content; when one changes, change the other in the same pass.
>
> **This is not legal advice.** The legal section summarises public analyses as of 2026-12-10; a lawyer must confirm it before real candidate data is used.

## 1. The question

A review of the repo (2026-12-10) found that AmberX is not yet a fully automated tool or skill. The only runnable code is `anonymize.py` and `score.py`. In the pilot, Claude's CV assessment, the parser and the JD reading were all done by hand. This document answers two questions:

1. Of everything a TA does, what can be automated, and how far?
2. In what order should it be built?

## 2. Four automation levels

| Level | Name | Machine does | Person does |
|---|---|---|---|
| **L0** | Manual | — | Everything |
| **L1** | Machine drafts | Drafts, suggests | Reads, edits, sends or decides themselves |
| **L2** | Machine runs, person approves | Runs the whole flow, stops at an approval gate | Approves or rejects at the gate |
| **L3** | Fully automatic | Runs and sends outward | Audits afterwards |

In this document, "automate everything" means **every task reaches the highest level the law and the risk allow**. It does not mean every task reaches L3.

## 3. The legal ceiling: what may not reach L3

| Instrument | Main point for recruitment | Consequence |
|---|---|---|
| **Law on Artificial Intelligence No. 134/2025/QH15** (passed 10/12/2025, in force 1/3/2026) | Analyses (Luat Vietnam, Conventus) place recruitment in the high-risk AI group. The example given: a hiring tool must not automatically exclude candidates on age or ethnicity without lawful justification. According to Forvis Mazars, the list of high-risk systems is in Decision 33/2026/QD-TTg (in force 15/8/2026); **not checked against the original text** | AmberX is likely high-risk. Registration, assessment and human-oversight duties must be checked against the original text |
| **Personal Data Protection Law No. 91/2025/QH15** + Decree 356/2025 (in force 1/1/2026) | Per summaries: profiling and automated decision-making are high-risk activities that need consent. Data subjects may object to processing. Recruitment data must be deleted when the person is not hired, unless agreed otherwise (see [06/60](../06-Database-Reference/en/60-compliance-and-data-residency.md)) | Separate consent is needed for AI scoring, plus a way for candidates to object |
| **GDPR Art. 22** (when candidates are in the EU) | A person may refuse a decision based solely on automated processing when it significantly affects them | Rejecting or inviting to interview must be decided by a real person |
| **EU AI Act, Annex III** (when selling into the EU) | Recruitment is a high-risk system. The Digital Omnibus moves the deadline from 2/8/2026 to **2/12/2027**; sources differ on whether it is formally in force | Not a priority while AmberX is used only in Vietnam |
| **Electronic labour contracts**: Labour Code 2019 Art. 14, Law on E-Transactions 2023, Decree 337 | An electronic contract must go through an eContract provider, with a certified digital signature, identity verification, and upload to the national platform (per HSF Kramer, Baker McKenzie) | AmberX should only draft the offer letter. Signing is left to an eContract provider |

**Conclusion:** every decision that affects a candidate (reject, invite to interview, offer) stops at **L2**. This is the `PRO-3` principle already in [spec 07](../02-BA-Specification/07-security-compliance-and-data-governance-spec.md): AmberX supports decisions, it does not make them. The new laws do not make this principle obsolete; they make it stricter.

## 4. Task by task: how far it can go

The **Phase** column is the proposed order in §6. ❌ means not built.

### 4.1 Before posting

| Task | Max level | How | Phase |
|---|---|---|---|
| Intake with the hiring manager | L1 | Intake checklist; Claude asks about whatever is missing, then generates `requisition.json` (criteria, weights, mandatory rules). The person settles the weights | 2 |
| Turn the JD into criteria | L2 | Claude reads the JD and proposes criteria; the person approves before scoring. This is the step the pilot does by hand | **1** |
| JD Check (spec 14) | L2 | Already specified | 2 |
| Salary against the market | L1 | Only internal accumulated data, plus sourced public figures ([03](03-talent-supply-and-jd-market-reference_EN.md)) | 4 |
| Hiring plan (rounds, interviewers) | L1 | Plan template per role type | 2 |

### 4.2 Finding candidates

| Task | Max level | How | Phase |
|---|---|---|---|
| Post to job boards | L2 | TopCV connects by access token and webhook, but through an ATS partner (e.g. Base E-Hiring), depending on account tier. **No public API documentation found** | 4 |
| Bring CVs from job boards into AmberX | L2 | TopCV webhook. **VietnamWorks stopped sending candidate information to API partners from 15/11/2023** because of Decree 13, so uploads stay manual (consistent with upload-first) | 4 |
| Rediscover past candidates in your own pool | L2 | Vector search over your own data ([01](01-own-data-asset-and-vector-search_EN.md)), only for people with `talent_pool` consent | 3 |
| Search LinkedIn, headhunt, outreach messages | ❌ | Still excluded, for the reasons in [00 §4](00-strategic-direction-decision-log_EN.md): no cost ceiling, data not collected by you, closed APIs. This research does not reopen that decision | — |

### 4.3 Screening and assessment

| Task | Max level | How | Phase |
|---|---|---|---|
| Read PDF/DOCX CVs | L3 | Convert the file to text before anonymisation. Internal step, no decision involved | **1** |
| Anonymisation + Privacy Gate | L3 | Already built. Still needs graduation-year masking and NER (findings #9, #10) | **1** (grad year), 2 (NER) |
| Parser: years of experience, location | L2 | Claude extracts from the anonymised copy; `score.py` checks the data types | **1** |
| Claude assessment per criterion | L2 | Per the spec 04 §4.1 schema. Checks V2–V4 already exist in `score.py` | **1** |
| Scoring, ranking, report | L2 | Already built. The person approves the shortlist | **1** |
| Screening calls | L1 | The machine drafts questions per person's gaps (motivation, expected salary, notice period). The person makes the call. No AI voice interviews: that is a decision with impact, and the candidate experience is poor | 2 |
| Interview question kit | L2 | Generated from the existing `missing_requirements` and `why_not_items` | 2 |
| Interview scheduling | L2 | Google Calendar API or Microsoft Graph finds free slots and sends invites once the person approves. Vendor surveys put scheduling at about **35–38% of recruiter time**, the largest time saving outside scoring | 3 |
| Collect interview feedback, prepare debrief | L2 | Structured feedback form; Claude summarises and flags where interviewers disagree. Also an input for spec 15 | 2 |

### 4.4 Offer

| Task | Max level | How | Phase |
|---|---|---|---|
| Propose the offer amount | L1 | Suggest from internal salary bands; the person decides | 4 |
| Negotiate, handle counter-offers | L0 | Relationship work | ❌ |
| Draft the offer letter | L1 | Template + data; the person sends | 3 |
| Sign the contract | — | eContract provider (Decree 337); AmberX does not do this | ❌ |
| Reference checks | L1 | The machine drafts questions; the person calls. Needs the candidate's separate consent | 4 |

### 4.5 Candidate communication

| Task | Max level | How | Phase |
|---|---|---|---|
| Acknowledge CV receipt, schedule reminders | L3 | Fixed templates, no assessment content | 3 |
| Rejection letters | L2 | Claude drafts from the real reasons; the person approves. Not sent automatically, because it is the result of a decision | 3 |
| Keep the candidate engaged during the notice period | L1 | Reminders for the TA | 4 |

### 4.6 Administration and reporting

| Task | Max level | How | Phase |
|---|---|---|---|
| Record pipeline status | L3 | Each human approval writes to the audit trail (already in the spec) | 2 |
| Funnel metrics (time-to-fill, stage conversion, source) | L3 | Computed from pipeline status. No status, no numbers | 3 |
| Period, region and source reports | L3 | Already in specs 08 and 14 | 3 |
| Consent and on-time deletion | L3 | Event-based deletion job (end of hiring), audited. See [06/60 §4](../06-Database-Reference/en/60-compliance-and-data-residency.md) | 2 |
| Update the ATS | L2 | Only when there is a real ATS to connect | 4 |

### 4.7 After hiring

| Task | Max level | How | Phase |
|---|---|---|---|
| Record probation outcome | L2 | Short form after 2 months. The truest "quality of hire" label to compare against AmberX scores | 3 |
| Compare scores with real outcomes to tune weights | L1 | A report suggests; the person adjusts. Weights are never self-tuned (see [00 §10](00-strategic-direction-decision-log_EN.md)) | 4 |

## 5. Summary

| Level | Tasks | Examples |
|---|---|---|
| L3 | 7 | Read files, anonymise, reminders, record status, metrics, delete data |
| L2 | 14 | Read the JD, assess CVs, score, schedule, rejection letters |
| L1 | 9 | Intake, screening calls, offer, references |
| L0 / not built | 3 | Sourcing, negotiation, contract signing |

21 of 33 tasks can be run by the machine (L2, L3), with the person only approving at a few gates. What remains for the person is the decisions and the relationship work. That is also the most valuable part of a TA's job.

## 6. Build order

| Phase | Content | Form | Precondition |
|---|---|---|---|
| **1 — Automate the scoring flow** | Read PDF/DOCX → anonymise → Claude reads JD and CVs → validate → score → report, in one command. **Built 2026-12-10:** [`amberx-screen`](../.claude/skills/amberx-screen/SKILL.md), test-run results in the [pilot findings](../07-Pilot-Test-Run/07-report/REQ-2026-001_findings_EN.md) #11–15 | Claude Code skill in the repo, no API key | None. Simulated data only |
| 2 — Around scoring | Intake, interview kit, feedback summary, pipeline status, consent. **The part that needs no database was built 2026-12-11 in AmberX 2.0:** [06](06-amberx-2.0_EN.md) | Extend the skill + new specs | Decide the 8 scoring-formula findings |
| 3 — Communication and scheduling | Scheduling, letters, reminders, metrics, probation outcome | Needs calendar and email connections | A database (Neon) and consent |
| 4 — External integrations | Job boards, ATS, offer, salary bands | Backend calling the Anthropic API (spec 04) | A real customer or partner |

## 7. Before using real data

1. Decide the 8 scoring-formula findings ([pilot](../07-Pilot-Test-Run/07-report/REQ-2026-001_findings_EN.md)). Automating a wrong formula only makes it wrong faster.
2. Mask graduation years (finding #9).
3. Lawyer to confirm: whether AmberX is high-risk AI under Law 134/2025 and Decision 33/2026; consent for AI scoring; the cross-border transfer file for sending data to Claude.
4. Do not put CVs from your current employer in without permission.

## 8. Sources

Vietnamese law:
- [Baker McKenzie — Vietnam AI Law: foundation and outlook (2/2026)](https://www.bakermckenzie.com/en/insight/publications/2026/02/vietnam-artificial-intelligence-law-foundation-and-outlook)
- [Rajah & Tann — AI Law takes effect 1/3/2026](https://www.rajahtannasia.com/viewpoints/new-law-on-artificial-intelligence-takes-effect-on-1-march-2026/)
- [Luat Vietnam — Novel provisions in the AI Law](https://luatvietnam.vn/legal-updates/novel-provisions-in-the-law-on-artificial-intelligence-and-recommendations-for-further-improvement-892-110200-article.html)
- [Conventus Law — Navigating Vietnam's new AI law](https://conventuslaw.com/report/navigating-vietnams-new-ai-law/)
- [Forvis Mazars — AI adoption in Vietnam (Decision 33/2026)](https://www.forvismazars.com/vn/en/insights/vietnam-updates/thought-catalysts/ai-adoption-in-vietnam)
- [PDP Law 91/2025/QH15 (English, LuatVietnam)](https://english.luatvietnam.vn/dan-su/law-on-personal-data-protection-law-no-91-2025-qh15-405135-d1.html)
- [FPF — Making sense of Vietnam's data protection regime (1/2026)](https://fpf.org/wp-content/uploads/2026/01/January-2026-FPF-Issue-Brief-Making-Sense-of-Vietnams-Latest-Data-Protection-and-Governance-Regime-1.pdf)
- [HSF Kramer — New electronic labour contract framework](https://www.hsfkramer.com/zh/notes/employment/2026-posts/compliance-check-vietnam-new-electronic-labour-contract-framework)
- [Baker McKenzie — New decree on electronic labour contracts (4/2026)](https://www.bakermckenzie.com/en/insight/publications/2026/04/vietnam-new-decree-on-electronic-labor-contract)

EU:
- [Gibson Dunn — EU AI Act Omnibus agreement](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement)
- [Orrick — Digital Omnibus finalizes 8 changes (7/2026)](https://www.orrick.com/ja-JP/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes)
- [DLA Piper — Proposed deferral of high-risk obligations](https://knowledge.dlapiper.com/dlapiperknowledge/globalemploymentlatestdevelopments/2026/The-Digital-AI-Omnibus-Proposed-deferral-of-high-risk-AI-obligations-under-the-AI-Act)

Integrations and recruiter time:
- [Base — Connecting Hiring with TopCV](https://help.base.vn/support/solutions/articles/63000285268-base-hiring-guide-to-integrating-hiring-and-topcv)
- [Base — Connecting with VietnamWorks](https://help.base.vn/support/solutions/articles/63000285269-base-e-hiring-how-to-integrate-hiring-with-vietnamwork)
- [UC Today — Hiring AI stops at the apply button](https://www.uctoday.com/talent-hcm-platforms/hiring-ai-stops-at-the-apply-button-benchmark-study-finds/) (vendor figures)
- [GoodTime — Hiring statistics](https://goodtime.io/blog/talent-operations/hiring-statistics/) (vendor figures)
