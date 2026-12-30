# What you write for each CV

The source of truth is `02-BA-Specification/04-claude-integration-spec.md` §3.2 (rules) and §4.1 (schema). Worked examples are in `07-Pilot-Test-Run/04-ai-analysis/`. `CAND-004.json` is the sparse-CV case and `CAND-003.json` is the hard-reject case.

## Assessment rules (spec 04 §3.2, condensed)

1. Use only what the ai_cv and the JD say. Bring in no outside facts.
2. For each criterion give a match state, verbatim quotes, a provenance label and a confidence level.
3. Provenance is one of:
   - `cv_explicit`: the CV states it
   - `ai_inferred`: you concluded it; say why in `assessment`
   - `missing`: the CV does not say
4. Missing ≠ negative. Use `unknown` + `missing` and add a `validation_needed` why-not item.
5. No score, percentage, rank or decision anywhere.
6. Do not infer or mention protected attributes, even if the CV hints at them.
7. Judge job-related evidence only.
8. When the CV is too thin to judge a criterion, use `unknown`. Don't guess.

## `04-ai-analysis/CAND-NNN.json`

Exactly these top-level keys, no others:

```json
{
  "candidate_id": "CAND-001",
  "criterion_assessments": [
    {
      "criterion_id": "crit_experience",
      "match_state": "matched | partially_matched | not_matched | unknown",
      "assessment": "one or two sentences, in the user's language",
      "evidence": [
        {"quote": "<verbatim substring of the ai_cv>", "location_hint": "Work Experience, position 1",
         "provenance": "cv_explicit | ai_inferred", "confidence": "high | medium | low"}
      ],
      "provenance": "cv_explicit | ai_inferred | missing",
      "confidence": "high | medium | low"
    }
  ],
  "mandatory_findings": [
    {"rule_id": "mr_s4hana", "status": "met | not_met | unknown", "evidence_ref": "Work Experience, position 1", "note": "..."}
  ],
  "strengths": [{"text": "...", "evidence_ref": "...", "provenance": "cv_explicit | ai_inferred"}],
  "weaknesses": [{"text": "...", "evidence_ref": "... or null", "provenance": "cv_explicit | ai_inferred | missing"}],
  "missing_requirements": [{"requirement": "...", "note": "...", "provenance": "missing"}],
  "why_not_items": [{"text": "...", "type": "validation_needed | confirmed_concern", "evidence_ref": "... or null"}],
  "recommendation": "proceed | review | reject_suggested",
  "recommendation_rationale": "...",
  "model_confidence": "high | medium | low"
}
```

Checks the engine runs, so get them right the first time:
- **Exactly one entry per criterion** in `requisition.json`, no more and no fewer.
- **`mandatory_findings`:** one entry for every rule whose condition is `{"source": "ai_finding"}`. Field-based rules are evaluated by the engine from the profile, so leave them out.
- **Quotes:** copy them character for character, including the CV's own spelling and missing diacritics. Keep each quote short (one line or clause). Whitespace and case are normalised, nothing else.
- **States without evidence:** a state other than `unknown` must have at least one quote, or the engine downgrades it to `unknown`.
- **Names:** never put a real name in the analysis. Only the `CAND-` id. The engine rejects outputs that contain a vault name.

### `depth`: how strong the evidence is

Add `depth` to every `experience` and `technical_skills` entry that is `matched` or `partially_matched`. One item per required skill (the exact string) or per kind of experience (`sap_years`, `eam_years`). It is a label with a quote, never a number; the formula decides what a label is worth.

```json
"depth": [{"item": "SAP S/4HANA", "level": "owned", "quote": "<verbatim>", "last_used": 2025}]
```

| `level` | Use it when the quote shows |
|---|---|
| `mentioned` | the name only, a skills list, or a total the person states ("8 years of SAP") |
| `dated` | work on a named project or job, with a period, but not what this person was in charge of ("took part in the upgrade") |
| `owned` | what this person was in charge of or did themselves ("led", "in charge of maintenance plans") |
| `proven` | the same, plus scale or a result that can be checked ("owned the migration of 40,000 records") |
| `none` | the CV says they have not done it |

- Take the lower level when in doubt. A senior job title alone is not `owned`. Big or famous employers do not raise a level.
- Leave out a skill the CV does not mention; the engine treats it as not known.
- `last_used`: the last year the CV shows it in use, this year if the job is current, `null` if undated. It is shown to the recruiter and never scored.
- In a call analysis, the same `depth` list may go in a `criterion_updates` entry, with quotes from the notes.

Formulas without an evidence block (such as `amberx-default`) ignore `depth`; `amberx-evidence` refuses an analysis without it.

## `02-anonymized/parsed_profiles.json`

One object keyed by candidate id (keep any `_note` key that is already there):

```json
"CAND-001": {
  "sap_years": 8.8,
  "eam_years": 7.7,
  "years_source": "dates | summary_statement_only | none",
  "education_level": "bachelor | master | phd | college | null",
  "education_field": "engineering | ... | null",
  "location": {"city": "Ho Chi Minh City", "country": "Vietnam"},
  "skills_normalized": ["<exact strings from the technical_skills criterion>"],
  "parse_confidence": 0.95
}
```

- **`<x>_years`:** one per `min_<x>_years` key in the experience criterion. Compute it from the work-history date ranges up to today, merge overlapping periods, round to 1 decimal, and set `years_source: "dates"`. If the CV only states a total ("8 years of SAP"), use that number with `summary_statement_only`. If neither exists, use `null` with `none`.
- **`skills_normalized`:** only the required skills the CV shows evidence of, spelled exactly as in the criterion.
- **`location`:** city and country only. It is already generalised in the ai_cv. Use `null` if absent.
- **`parse_confidence`:** how cleanly the text came through. About 0.95 for md/docx/txt with clear sections, 0.85 for a text PDF, lower when the text is garbled, columns are interleaved or dates are unreadable. The ai_cv header doesn't say the source type; judge from the text.

## `04-ai-analysis/calls/CAND-NNN.json` (after a screening call)

From `02-anonymized/calls/CAND-NNN.md` only. Leave out any part the notes do not cover.

```json
{
  "candidate_id": "CAND-004",
  "criterion_updates": [
    {"criterion_id": "crit_industry", "match_state": "matched | partially_matched | not_matched",
     "assessment": "one sentence", "quotes": ["<verbatim from the notes>"]}
  ],
  "mandatory_updates": [{"rule_id": "mr_english_b2", "status": "met | not_met", "quote": "<verbatim>"}],
  "profile_updates": {"eam_years": {"value": 4, "quote": "<verbatim>"},
                      "skills_normalized": {"value": ["Data migration"], "quote": "<verbatim>"}},
  "resolved_why_not": [{"index": 0, "quote": "<verbatim>"}],
  "logistics": {"expected_salary": "<verbatim>", "notice_period": "...", "available_from": "...",
                "motivation": "...", "other_offers": "...", "work_mode": "..."}
}
```

- Judge an answer like a CV line: "yes, I did that" with no project, year or role stays unknown, so leave it out.
- `resolved_why_not.index` counts from 0 in the CV analysis's `why_not_items`; use it when the answer settles that item. It then disappears from the questions.
- The engine drops anything without a quote found in the notes. It applies an update only where the CV was `unknown` or `partially_matched`; anything else that disagrees is shown as a conflict.
- What was said is labelled `candidate_stated` and, where the criterion has `evidence_required`, capped at `evidence_inference_cap`. `logistics` is never scored.
