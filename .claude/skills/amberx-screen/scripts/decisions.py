"""AmberX human decisions (spec 00 human-in-the-loop, PRO-3): the recruiter's own
shortlist / hold / reject / advance decisions, with a reason, in an append-only log.

06-output/decisions.jsonl - one JSON object per line, never rewritten. The latest line
per candidate is that candidate's current state. Each line also stores what the
3.0 analytics (spec 08, 14, 15) will need, so months of real data exist by then:
stage, date, source channel, generalised region, and the score at decision time.

Only CAND ids are stored. A reason that contains a contact detail, a vault name or a
protected attribute is refused, so the log stays safe to keep and to analyse.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

DECISIONS = ("shortlist", "advance", "hold", "reject", "offer", "accepted", "declined", "hired", "withdrawn")
STAGES = ("screening", "phone_screen", "interview", "final", "offer", "onboarding")
SOURCES = ("linkedin", "topcv", "vietnamworks", "careerviet", "itviec", "topdev", "facebook", "zalo", "referral", "website",
           "agency", "talent_pool", "other")
PROTECTED = re.compile(r"\b(age|tuổi|gender|giới tính|sex|marital|hôn nhân|lập gia đình|religion|tôn giáo|ethnic|"
                       r"dân tộc|health|sức khỏe|sức khoẻ|appearance|ngoại hình|height|chiều cao|weight|cân nặng|"
                       r"quê quán|hometown|hộ khẩu|pregnan|mang thai|có thai|disabilit|khuyết tật)\b", re.I)
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|(?:\+?84|\+65|\b0)\d[\d .-]{7,12}\d|https?://\S+", re.I)


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d")


def log_path(run: Path) -> Path:
    return run / "06-output" / "decisions.jsonl"


def read_all(run: Path) -> list[dict]:
    p = log_path(run)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def latest(run: Path) -> dict[str, dict]:
    out = {}
    for rec in read_all(run):
        out[rec["candidate_id"]] = rec
    return out


def reason_problems(text: str, run: Path) -> list[str]:
    errs = []
    if len(text.strip()) < 5:
        errs.append("reason is required (at least a short sentence)")
    if CONTACT.search(text):
        errs.append("reason contains an email, phone number or link; remove it")
    if PROTECTED.search(text):
        errs.append("reason mentions a protected attribute (spec 00 PRO-2); give a job-related reason")
    vault_p = run / "01-input" / "identity_vault.json"
    if vault_p.exists():
        folded = _fold(text)
        for v in json.loads(vault_p.read_text(encoding="utf-8")).values():
            name = (v.get("full_name") or "").strip()
            if name and _fold(name) in folded:
                errs.append("reason contains a candidate's real name; use the CAND id")
                break
    return errs


def record(run: Path, cid: str, decision: str, reason: str, stage: str, source: str | None,
           by: str, note: str | None = None, on: str | None = None) -> dict:
    """`on`: the day it really happened, when it is recorded later (spec 08 FN-1)."""
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}")
    if source and source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    if not (run / "02-anonymized" / f"{cid}.privacy_report.json").exists():
        raise ValueError(f"{cid} is not a candidate of this run")
    try:
        day = dt.date.fromisoformat(on) if on else None
    except ValueError:
        raise ValueError("--on must look like 2027-01-15") from None
    if day and day > dt.date.today():
        raise ValueError("--on is in the future")
    errs = reason_problems(reason, run) + (reason_problems(note, run) if note else [])
    if errs:
        raise ValueError("; ".join(dict.fromkeys(errs)))

    score_p = run / "06-output" / "scores" / f"{cid}.score.json"
    score = json.loads(score_p.read_text(encoding="utf-8")) if score_p.exists() else {}
    profiles_p = run / "02-anonymized" / "parsed_profiles.json"
    loc = {}
    if profiles_p.exists():
        loc = (json.loads(profiles_p.read_text(encoding="utf-8")).get(cid) or {}).get("location") or {}
    prev = latest(run).get(cid)
    rec = {
        "ts": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "candidate_id": cid,
        **({"occurred_on": on} if on else {}),
        "stage": stage,
        "decision": decision,
        "reason": reason.strip(),
        "note": (note or "").strip() or None,
        "decided_by": by,
        "source": source or (prev or {}).get("source"),
        "region": {"city": loc.get("city"), "country": loc.get("country")} if loc else None,
        "score_at_decision": score.get("overall_score"),
        "band_at_decision": score.get("band"),
        "mandatory_status": score.get("mandatory_status"),
        "criteria_version": score.get("criteria_version"),
        "engine_version": score.get("engine_version"),
    }
    p = log_path(run)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec
