"""AmberX funnel: how far candidates got, from the decision log. No AI, no names, no extra data entry.

Counts the furthest stage each candidate reached (spec 08 FN-2), so someone rejected after an
interview still counts as interviewed. A rate always names what it is a share of (SPEC-ANLY-002).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import decisions as dec

STEPS = ("received", "screened", "shortlisted", "interviewed", "offered", "accepted", "hired")
VI = {"received": "Nhận CV", "screened": "Đã chấm", "shortlisted": "Vào shortlist", "interviewed": "Đã phỏng vấn",
      "offered": "Đã offer", "accepted": "Nhận offer", "hired": "Đã đi làm"}
EN = {"received": "CVs received", "screened": "Scored", "shortlisted": "Shortlisted", "interviewed": "Interviewed",
      "offered": "Offered", "accepted": "Accepted", "hired": "Started"}
SMALL = 5


def level(records: list[dict], scored: bool) -> int:
    n = 1 if scored else 0
    for r in records:
        if r["decision"] in ("shortlist", "advance"):
            n = max(n, 2)
        if r["stage"] in ("interview", "final") and r["decision"] != "shortlist":
            n = max(n, 3)
        if r["decision"] in ("offer", "declined") or r["stage"] in ("offer", "onboarding"):
            n = max(n, 4)
        if r["decision"] == "accepted":
            n = max(n, 5)
        if r["decision"] == "hired":
            n = 6
    return n


def vault(run: Path) -> dict:
    p = run / "01-input" / "identity_vault.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def log(run: Path) -> dict[str, list[dict]]:
    out: dict[str, list] = {}
    for rec in dec.read_all(run):
        out.setdefault(rec["candidate_id"], []).append(rec)
    return out


def sources(run: Path) -> dict[str, str]:
    """Channel per candidate: set with `source`, else the last one given with a decision."""
    out = {cid: r["source"] for cid, recs in log(run).items() for r in recs if r.get("source")}
    p = run / "06-output" / "sources.json"
    return {**out, **(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})}


def collect(runs: list[Path]) -> dict:
    counts = Counter()
    for run in runs:
        rp = run / "06-output" / "ranking.json"
        scored = {r["candidate_id"] for r in json.loads(rp.read_text(encoding="utf-8"))} if rp.exists() else set()
        recs = log(run)
        for cid in set(vault(run)) | scored:
            for s in STEPS[:level(recs.get(cid, []), cid in scored) + 1]:
                counts[s] += 1
    return {"runs": len(runs), "steps": [(s, counts[s]) for s in STEPS]}
