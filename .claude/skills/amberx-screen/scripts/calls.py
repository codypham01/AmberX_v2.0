"""AmberX screening calls: what the candidate said on the phone goes back into the assessment.

  01-input/calls/CAND-NNN.md       the sheet the recruiter fills in during the call. Raw: Claude never opens it.
  02-anonymized/calls/CAND-NNN.md  the same notes, masked and passed by the gate. Claude reads this one.
  04-ai-analysis/calls/CAND-NNN.json  what Claude matched to the criteria, every item with a verbatim quote.

Rules the engine enforces when it merges a call into a CV assessment:
  - Every update needs a quote that is in the masked notes; the rest is dropped and logged.
  - A call only fills gaps: a criterion the CV left unknown or partial. If it contradicts something the
    CV already settles, nothing changes and the conflict is shown for a person to resolve.
  - What was said is labelled candidate_stated. Where the criterion needs evidence it is capped
    like an AI inference (evidence_inference_cap): a claim on the phone is not proof.
  - Salary, notice period and similar are shown to the recruiter and never scored.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata
from pathlib import Path

import anonymize as an

LOGISTICS = (("expected_salary", "Lương mong muốn"), ("notice_period", "Thời gian báo trước"),
             ("available_from", "Có thể đi làm từ"), ("motivation", "Lý do muốn đổi việc"),
             ("other_offers", "Đang có offer hoặc quy trình khác"), ("work_mode", "Hình thức làm việc mong muốn"))
STATES = {"matched", "partially_matched", "not_matched"}
TOP = {"candidate_id", "criterion_updates", "mandatory_updates", "profile_updates", "resolved_why_not", "logistics"}
_ANSWERED = re.compile(r"^(?:Trả lời|" + "|".join(re.escape(v) for _, v in LOGISTICS) + r")[ \t]*:[ \t]*\S", re.M)
FREE_HEAD = "## Ghi chú thêm"


def raw_path(run: Path, cid: str) -> Path:
    return run / "01-input" / "calls" / f"{cid}.md"


def masked_path(run: Path, cid: str) -> Path:
    return run / "02-anonymized" / "calls" / f"{cid}.md"


def analysis_path(run: Path, cid: str) -> Path:
    return run / "04-ai-analysis" / "calls" / f"{cid}.json"


def sheet(cid: str, questions: list[str]) -> str:
    lines = [f"# Phiếu gọi sàng lọc - {cid}", "",
             "Ghi ngắn, đúng lời ứng viên. Hỏi kỹ dự án nào, năm nào, vai trò gì. Bỏ trống câu chưa hỏi.", "",
             "## Câu hỏi", ""]
    for i, q in enumerate(questions, 1):
        lines += [f"{i}. {q}", "Trả lời: ", ""]
    lines += ["## Thông tin chung (không tính điểm)", ""]
    lines += [f"{label}: " for _, label in LOGISTICS]
    return "\n".join(lines + ["", FREE_HEAD, "", ""])


def is_filled(text: str) -> bool:
    return bool(_ANSWERED.search(text)) or bool(text.partition(FREE_HEAD)[2].strip())


def mask(cid: str, text: str, name: str | None) -> tuple[str, list[str]]:
    """Masked notes and what the gate still finds. No CV-header rules here: a start date is not a birthday."""
    noop = lambda cat, n=1: None  # noqa: E731
    body = "\n".join(an.mask_inline(ln, noop) for ln in unicodedata.normalize("NFC", text).splitlines()) + "\n"
    body = an.mask_contacts(body, noop)
    if name:
        body = an.name_regex(name).sub(cid, body)
        rx = an.called_name_regex(name)
        body = rx.sub(cid, body) if rx else body
    return body, an.privacy_gate(body, name)


def prepare(run: Path) -> list[tuple[str, str]]:
    """Mask every filled-in sheet. Returns [(cid, 'ready' | 'empty' | 'blocked: ...')]."""
    vault_p = run / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    out = []
    for f in sorted((run / "01-input" / "calls").glob("CAND-*.md")):
        cid, text = f.stem, f.read_text(encoding="utf-8-sig")
        dst = masked_path(run, cid)
        if not is_filled(text):
            out.append((cid, "empty"))
            continue
        body, remaining = mask(cid, text, (vault.get(cid) or {}).get("full_name"))
        if remaining:
            dst.unlink(missing_ok=True)
            out.append((cid, "blocked: " + ", ".join(remaining)))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or dst.read_text(encoding="utf-8") != body:
            dst.write_text(body, encoding="utf-8")
        out.append((cid, "ready"))
    return out


def state(run: Path, cid: str) -> str:
    """none / sheet / ready (Claude still has to read it) / stale (notes changed since) / done"""
    m, a = masked_path(run, cid), analysis_path(run, cid)
    if a.exists() and m.exists():
        return "stale" if m.stat().st_mtime > a.stat().st_mtime else "done"
    return "ready" if m.exists() else "sheet" if raw_path(run, cid).exists() else "none"


def merge(analysis: dict, prof: dict, call: dict, notes: str, norm) -> tuple[dict, dict, dict, list[str]]:
    """(analysis, profile, call record for the report, log). Inputs are not modified."""
    extra = set(call) - TOP
    if extra:
        raise ValueError(f"trường lạ {sorted(extra)}")
    if call.get("candidate_id") != analysis.get("candidate_id"):
        raise ValueError("candidate_id không khớp")
    a2, p2, log = copy.deepcopy(analysis), copy.deepcopy(prof), []
    rec = {"applied": [], "conflicts": [], "logistics": {}, "resolved_why_not": []}
    hay = norm(notes)

    def quoted(q, what):
        ok = isinstance(q, str) and len(q.strip()) >= 2 and norm(q) in hay
        if not ok:
            log.append(f"Cuộc gọi: trích dẫn cho {what} không có trong ghi chú → bỏ")
        return ok

    by_id = {a["criterion_id"]: a for a in a2["criterion_assessments"]}
    for u in call.get("criterion_updates") or []:
        cid = u.get("criterion_id")
        if cid not in by_id or u.get("match_state") not in STATES:
            raise ValueError(f"criterion_updates: tiêu chí hoặc match_state sai ({cid})")
        quotes = [q for q in u.get("quotes") or [] if quoted(q, cid)]
        if not quotes:
            continue
        cur = by_id[cid]
        gain = [d for d in u.get("depth") or [] if quoted(d.get("quote"), f"{cid} ({d.get('item')})")]
        if gain and (cur["match_state"] in ("unknown", "partially_matched") or cur["match_state"] == u["match_state"]):
            cur["depth"] = (cur.get("depth") or []) + [{**d, "stated": True} for d in gain]  # the engine keeps the strongest per item
        if cur["match_state"] not in ("unknown", "partially_matched"):
            if cur["match_state"] != u["match_state"]:
                rec["conflicts"].append({"criterion_id": cid, "cv_state": cur["match_state"],
                                         "call_state": u["match_state"], "quote": quotes[0]})
            continue
        rec["applied"].append({"criterion_id": cid, "from": cur["match_state"], "to": u["match_state"]})
        cur["evidence"] = cur["evidence"] + [
            {"quote": q, "location_hint": "Cuộc gọi sàng lọc", "provenance": "candidate_stated", "confidence": "medium"}
            for q in quotes]
        cur.update(match_state=u["match_state"], provenance="candidate_stated", assessment=u.get("assessment") or "")

    finds = {f["rule_id"]: f for f in a2["mandatory_findings"]}
    for u in call.get("mandatory_updates") or []:
        rid, st = u.get("rule_id"), u.get("status")
        if rid not in finds or st not in ("met", "not_met"):
            raise ValueError(f"mandatory_updates: rule_id hoặc status sai ({rid})")
        if not quoted(u.get("quote"), rid):
            continue
        if finds[rid]["status"] == "unknown":
            rec["applied"].append({"rule_id": rid, "from": "unknown", "to": st})
            finds[rid].update(status=st, note=f"Ứng viên nói khi gọi: \"{u['quote']}\"")
        elif finds[rid]["status"] != st:
            rec["conflicts"].append({"rule_id": rid, "cv_state": finds[rid]["status"], "call_state": st, "quote": u["quote"]})

    for key, u in (call.get("profile_updates") or {}).items():
        if not isinstance(u, dict) or not quoted(u.get("quote"), key):
            continue
        val = u.get("value")
        if key == "skills_normalized" and isinstance(val, list):
            p2[key] = list(dict.fromkeys((p2.get(key) or []) + [str(v) for v in val]))
        elif key.endswith("_years") and isinstance(val, (int, float)) and not isinstance(val, bool) and 0 <= val <= 60:
            if p2.get(key) is None:
                p2[key] = val
            elif p2[key] != val:
                rec["conflicts"].append({"field": key, "cv_state": p2[key], "call_state": val, "quote": u["quote"]})
        else:
            raise ValueError(f"profile_updates: trường hoặc giá trị sai ({key})")

    n_items = len(a2.get("why_not_items") or [])
    for r in call.get("resolved_why_not") or []:
        if isinstance(r, dict) and isinstance(r.get("index"), int) and 0 <= r["index"] < n_items and quoted(r.get("quote"), "why_not"):
            rec["resolved_why_not"].append(r["index"])
    for key, _ in LOGISTICS:
        val = (call.get("logistics") or {}).get(key)
        if val and quoted(val, key):
            rec["logistics"][key] = val
    return a2, p2, rec, log
