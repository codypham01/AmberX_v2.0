"""AmberX funnel: how far candidates got, from the decision log. No AI, no names, no extra data entry.

Counts the furthest stage each candidate reached (spec 08 FN-2), so someone rejected after an
interview still counts as interviewed. A rate always names what it is a share of (SPEC-ANLY-002).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import decisions as dec

STEPS = ("received", "screened", "shortlisted", "interviewed", "offered", "hired")
VI = {"received": "Nhận CV", "screened": "Đã chấm", "shortlisted": "Vào shortlist", "interviewed": "Đã phỏng vấn",
      "offered": "Đã offer", "hired": "Đã tuyển"}
EN = {"received": "CVs received", "screened": "Scored", "shortlisted": "Shortlisted", "interviewed": "Interviewed",
      "offered": "Offered", "hired": "Hired"}
SMALL = 5


def level(records: list[dict], scored: bool) -> int:
    n = 1 if scored else 0
    for r in records:
        if r["decision"] in ("shortlist", "advance"):
            n = max(n, 2)
        if r["stage"] in ("interview", "final") and r["decision"] != "shortlist":
            n = max(n, 3)
        if r["decision"] == "offer" or r["stage"] in ("offer", "onboarding"):
            n = max(n, 4)
        if r["decision"] == "hired":
            n = 5
    return n


def collect(runs: list[Path]) -> dict:
    counts, sources, hired_by = Counter(), Counter(), Counter()
    for run in runs:
        vp, rp = run / "01-input" / "identity_vault.json", run / "06-output" / "ranking.json"
        ids = set(json.loads(vp.read_text(encoding="utf-8"))) if vp.exists() else set()
        scored = {r["candidate_id"] for r in json.loads(rp.read_text(encoding="utf-8"))} if rp.exists() else set()
        log: dict[str, list] = {}
        for rec in dec.read_all(run):
            log.setdefault(rec["candidate_id"], []).append(rec)
        for cid in ids | scored:
            recs = log.get(cid, [])
            n = level(recs, cid in scored)
            for s in STEPS[:n + 1]:
                counts[s] += 1
            src = next((r["source"] for r in reversed(recs) if r.get("source")), None)
            if src:
                sources[src] += 1
                hired_by[src] += n >= 2
    return {"runs": len(runs), "steps": [(s, counts[s]) for s in STEPS],
            "sources": [(s, n, hired_by[s]) for s, n in sources.most_common()]}


def report(data: dict, title: str) -> str:
    L = [f"# Phễu tuyển dụng - {title}", "", f"Số vị trí: {data['runs']}. Tính theo bước xa nhất mỗi ứng viên đã tới.", "",
         "| Bước | Số ứng viên | So với bước trước |", "|---|---:|---:|"]
    prev = None
    for s, n in data["steps"]:
        rate = "" if prev is None else "-" if not prev else f"{100 * n / prev:.0f}% của {prev}"
        L.append(f"| {VI[s]} | {n} | {rate}{' ⚠️ mẫu nhỏ' if prev and prev < SMALL else ''} |")
        prev = n
    if data["sources"]:
        L += ["", "| Nguồn | Có quyết định | Vào shortlist |", "|---|---:|---:|"]
        L += [f"| {s} | {n} | {k} |" for s, n, k in data["sources"]]
        L += ["", "Chỉ tính ứng viên có ghi nguồn (`decide … --source`)."]
    return "\n".join(L) + "\n"
