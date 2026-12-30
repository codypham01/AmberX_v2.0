# 05 — Product Strategy

**Product:** TA Candidate Scoring & Analytics Tool (AmberX)
**Purpose:** Decision log for the *business/product* questions that sit above the BA specification — why this product, why this scope, why not the alternatives. Written as they were decided, not re-derived from the specs each time.
**Audience:** Founder / product owner (primary author of these decisions), anyone picking up the project later and needing to know *why* a boundary exists, not just what it is.
**Status:** Living document — append new decisions as sections; do not delete superseded ones, mark them superseded instead.

---

## What this folder is, and isn't

[`01-User-Requirements`](../01-User-Requirements), [`02-BA-Specification`](../02-BA-Specification), [`03-Workflows`](../03-Workflows), and [`04-User-Guide`](../04-User-Guide) describe **what the product is and how it behaves**. This folder describes **why it is scoped the way it is** — the market/competitive/legal/cost reasoning behind the boundaries those documents take as given. It is not a requirements document and carries no `FR-`/`SPEC-` IDs; it is a rationale record.

## Files

| # | File | Covers |
|---|---|---|
| 00 | [00-strategic-direction-decision-log.md](00-strategic-direction-decision-log.md) | Product-direction decisions: why AmberX's scope (over a sourcing-driven alternative), the Claude API cost/architecture model, the recommended first build, single-user P0 (§8), why talent-supply analytics are not sourcing (§9), and why CV signals never feed scores (§10) |
| 01 | [01-own-data-asset-and-vector-search.md](01-own-data-asset-and-vector-search.md) | How to build a proprietary, growing candidate database that does **not** depend on Claude for reuse — one-time extraction, then deterministic scoring / SQL filters / vector search; the tenant-isolation legal boundary that must be decided before P2 |
| 02 | [02-infrastructure-cost-and-database-choice.md](02-infrastructure-cost-and-database-choice.md) | Database hosting cost at each stage (free tier → paid), and why it's a predictable fixed cost unlike the variable Claude API spend |
| 03 | [03-talent-supply-and-jd-market-reference.md](03-talent-supply-and-jd-market-reference.md) | External reference for talent supply by city/region, easy- vs hard-to-fill job signals for 2026, the July 2025 province merger, and evidence on how JD wording affects applicant volume — every figure sourced and graded; why this is not sourcing is in `00` §9 |
| 04 | [04-cv-signals-and-offer-reference.md](04-cv-signals-and-offer-reference.md) | External research on which ways of writing a CV go with interviews and offers (spelling errors, layout, quantified results, gaps), which factors are reader bias (name, photo, gaps, employer / school brand), and how AmberX's evidence-based scoring reads a CV; why it is never used for scoring is in `00` §10 |
| 05 | [05-ta-automation-research.md](05-ta-automation-research.md) | Research on automating the rest of a TA's work: four automation levels (L0–L3), the legal ceiling (AI Law 134/2025, PDP Law 91/2025, GDPR Art. 22, EU AI Act, e-labour contracts) that keeps every candidate-affecting decision at human approval, a task-by-task table across the hiring lifecycle, and a four-phase build order starting with a Claude Code skill |
| 06 | [06-amberx-2.0.md](06-amberx-2.0.md) | AmberX 2.0: what the skill now does (runs on any machine and account, OCR / ZIP / XLSX input, HTML / Excel / Word / PDF export, JD Check, job posts per channel, screening calls, decision log, intake, interview kit, debrief, offers, email and calendar drafts, recruiting costs and reports), how it was tested, what was not verified and what is left for later |
| 07 | [07-ta-research-survey.md](07-ta-research-survey.md) | Anonymous survey of recruiters (25 questions, about 6–8 minutes, Vietnamese form) on daily TA work, sourcing channels, CV screening, scoring criteria, interviews, fairness and data, and AI tools; with a Google Apps Script ([07-ta-research-survey.gs](07-ta-research-survey.gs)) that builds the Google Form in your own account |
| 08 | [08-ta-survey-results.md](08-ta-survey-results.md) | Results of the first round of that survey (4 recruiters), compared with `05` and `06` |

**Languages:** every file except `08` (Vietnamese only) exists in Vietnamese (`NN-name.md`) and English (`NN-name_EN.md`) with the same content: [00 EN](00-strategic-direction-decision-log_EN.md) · [01 EN](01-own-data-asset-and-vector-search_EN.md) · [02 EN](02-infrastructure-cost-and-database-choice_EN.md) · [03 EN](03-talent-supply-and-jd-market-reference_EN.md) · [04 EN](04-cv-signals-and-offer-reference_EN.md) · [05 EN](05-ta-automation-research_EN.md) · [06 EN](06-amberx-2.0_EN.md) · [07 EN](07-ta-research-survey_EN.md). When one changes, the other changes in the same pass.

The detailed, scored database reference that `02` summarises — 16 options, verified pricing, Postgres build guide, object storage, legal constraints (VI + EN) — lives in [`06-Database-Reference`](../06-Database-Reference/README.md).

## Reading order

Read this **before** `02-BA-Specification` if the question is "why does the spec exclude X" rather than "what does the spec say about X". The BA specification enforces these decisions as concrete rules (e.g. the permanent exclusion of external sourcing in [`02-BA-Specification/00-product-vision-and-scope.md` §4.2](../02-BA-Specification/00-product-vision-and-scope.md)); this folder is where that exclusion is argued, not just stated.
