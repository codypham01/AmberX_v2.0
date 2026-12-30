"""AmberX interactive report: one HTML file that opens offline in any browser.

Data comes from the same collected results as the other exports, so it carries CAND ids, never
names. The page loads nothing from the network (its CSP forbids it) and sends nothing. Text from
CVs and from Claude is inserted as text, never as HTML.

The weight sliders only preview: they re-add the raw scores the engine already produced, in the
page, and save nothing. Changing the real weights still goes through Gate 1 and `score`.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import calls
import funnel
import labels

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def theme() -> str:
    return (ASSETS / "theme.css").read_text(encoding="utf-8")


def payload(data: dict, lang: str, questions_for, words: dict) -> dict:
    cfg = data["cfg"]
    fp = data["run"] / "03-config" / "formula.json"
    formula = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else {}
    policy = (formula.get("unknown") or {}).get("policy")
    by_crit = {c["criterion_id"]: c for c in cfg["criteria"]}

    def excluded(b):
        own = by_crit[b["criterion_id"]].get("unknown_score_policy")
        return b["match_state"] == "unknown" and (own == "exclude_and_renormalize" or policy == "exclude" and own != "zero")

    penalties = {r["mandatory_rule_id"]: r.get("penalty_pct") or 0 for r in cfg.get("mandatory_rules") or []}
    names = {**{k: c["name"] for k, c in by_crit.items()},
             **{r["mandatory_rule_id"]: r["description"] for r in cfg.get("mandatory_rules") or []}}
    cands = []
    for c in data["cands"]:
        s, a, d = c["score"], c["analysis"], data["decisions"].get(c["id"]) or {}
        factor = 1.0
        for f in s["mandatory_findings"]:
            if f["outcome"] == "failed_penalty":
                factor *= 1 - penalties.get(f["rule_id"], 0) / 100
        call = s.get("call") or {}
        cands.append({
            "id": c["id"], "rank": c["rank"], "score": s["overall_score"], "range": s.get("score_range"), "band": s.get("group") or s["band"],
            "confidence": s["confidence_level"], "known": s.get("known_criteria"), "coverage": s["evidence_coverage_pct"],
            "confScore": s["confidence_score"], "review": s.get("review_reasons") or [], "needsReview": bool(s.get("needs_review")),
            "mandatory": s["mandatory_status"], "open": bool(s.get("ask_first") or s.get("rules_open")),
            "askFirst": [f"{x['name']}: {x['assessment']}" for x in s.get("logistics") or [] if x["match_state"] != "matched"], "factor": factor,
            "rules": [{"text": f["description"], "status": f["status"], "outcome": f["outcome"], "note": f.get("note") or ""}
                      for f in s["mandatory_findings"]],
            "items": [{"id": b["criterion_id"], "raw": b["raw_score"], "state": b["match_state"], "prov": b["provenance"],
                       "text": b["assessment"], "excluded": excluded(b), "depth": [labels.depth(d, lang) for d in b.get("depth") or []],
                       "quotes": [{"q": e["quote"], "at": e.get("location_hint") or ""} for e in b["evidence"]]}
                      for b in s["breakdown"]],
            "strengths": [x["text"] if isinstance(x, dict) else str(x) for x in a.get("strengths") or []],
            "concerns": [w["text"] for w in a.get("why_not_items") or [] if w.get("type") == "confirmed_concern"],
            "questions": questions_for(c, words),
            "before": s.get("before_call"), "conflicts": [{**x, "name": names.get(x.get("criterion_id") or x.get("rule_id")) or x.get("field")} for x in call.get("conflicts") or []],
            "logistics": [[label, call["logistics"][k]] for k, label in calls.LOGISTICS if k in (call.get("logistics") or {})],
            "decision": {k: d.get(k) for k in ("decision", "stage", "reason")} if d else None,
        })
    # as scored: a formula may leave location out and share its weight among the rest
    shown = data["cands"][0]["score"]["breakdown"] if data["cands"] else cfg["criteria"]
    criteria = [{"id": b["criterion_id"], "name": b["name"], "weight": b["weight_pct"]} for b in shown]
    return {
        "lang": lang, "req": cfg["requisition_id"], "title": cfg.get("job_title", ""), "date": f"{dt.date.today():%d/%m/%Y}",
        "formula": f"{formula.get('label', '')} · {formula.get('formula_id', '?')}@{formula.get('version', '?')}" if formula else "",
        "note": (cfg.get("report_note") or "").lstrip("> ").replace("**", ""),
        "bands": cfg["band_thresholds"], "ceiling": cfg["hard_reject_ceiling"],
        "reviewLast": bool(formula.get("needs_review_ranked_after_verified")),
        "groups": formula.get("groups"), "criteria": criteria,
        "words": {**{k: labels.table(k, lang) for k in ("confidence", "state", "source", "decision")},
                  "band": {**labels.table("band", lang), **labels.table("group", lang)}}, "decisionTone": labels.TONE_OF,
        "blocked": data["blocked"], "cands": cands,
        "funnel": [[funnel.VI[s] if lang == "vi" else funnel.EN[s], n] for s, n in funnel.collect([data["run"]])["steps"]],
    }


def write(data: dict, path: Path, lang: str, questions_for, words: dict):
    p = payload(data, lang, questions_for, words)
    blob = json.dumps(p, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = (ASSETS / "report.html").read_text(encoding="utf-8").replace("/*__AMBERX_THEME__*/", theme(), 1)
    path.write_text(page.replace("__AMBERX_DATA__", blob, 1), encoding="utf-8")
