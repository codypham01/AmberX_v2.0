"""AmberX - Step 3: validate Claude's output + deterministic Scoring Engine + report.

Per 02-BA-Specification/03 (scoring), 05 (explainability), 04 §4.2 (validation chain).
Claude NEVER returns a score; the engine computes every number (AD-1).

Used by amberx.py (`score` command) and by the pilot wrapper in
07-Pilot-Test-Run/05-engine/score.py. Call load(run_dir) before anything else.
"""
import contextlib
import json
import operator
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

import anonymize as pii
import calls
import labels

ROOT: Path
CFG: dict
PROFILES: dict
OUT_SCORES: Path
OUT_REPORT: Path
VAULT_NAMES: list = []
FORMULA: dict = {}  # tunable parameters, see ../scoring/README.md; set by main() or set_formula()

DEFAULT_REPORT_NOTE = ("> Claude chỉ đánh giá bằng chứng trên bản CV đã ẩn danh; điểm do engine tính. "
                       "Khuyến nghị chỉ để tham khảo, recruiter là người quyết định.")

METRIC_TYPES = {"experience", "technical_skills", "industry", "certification", "education", "language", "location",
                "soft_skills", "custom"}
FORBIDDEN_CRITERIA = re.compile(r"\b(age|tuổi|gender|giới tính|sex|marital|hôn nhân|religion|tôn giáo|ethnic|dân tộc|"
                                r"health|sức kho|photo|ảnh|appearance|ngoại hình|height|chiều cao|weight|cân nặng|"
                                r"quê quán|hometown|pregnan|thai)\b", re.I)
FAILURE_ACTIONS = {"hard_reject", "score_penalty", "warning_only"}
UNKNOWN_POLICIES = {"neutral_partial": None, "zero": "zero", "exclude_and_renormalize": "exclude"}
OPS = {">=": operator.ge, ">": operator.gt, "==": operator.eq}
YEARS_SOURCES = {"dates", "summary_statement_only", "none"}


def read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{p.name}: không đọc được, sai cú pháp JSON ở dòng {e.lineno}, cột {e.colno}")


def load(run_dir: Path):
    """Point the engine at one run folder (same layout as 07-Pilot-Test-Run)."""
    global ROOT, CFG, PROFILES, OUT_SCORES, OUT_REPORT, VAULT_NAMES
    ROOT = Path(run_dir)
    CFG = read_json(ROOT / "03-config" / "requisition.json")
    pp = ROOT / "02-anonymized" / "parsed_profiles.json"
    PROFILES = read_json(pp) if pp.exists() else {}
    OUT_SCORES = ROOT / "06-output" / "scores"
    OUT_REPORT = ROOT / "07-report"
    vp = ROOT / "01-input" / "identity_vault.json"
    vault = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {}
    # Engine-side only: used to re-scan Claude's output for real names (V3). Never printed.
    VAULT_NAMES = [v["full_name"] for v in vault.values() if v.get("full_name")]


def set_formula(f: dict):
    global FORMULA
    FORMULA = f


def run_formula_path() -> Path:
    return ROOT / "03-config" / "formula.json"


def number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_config(require_approval: bool = True) -> list:
    """Problems with requisition.json that must block scoring. Empty list = OK."""
    if not isinstance(CFG, dict):
        return ["file phải là một object"]
    for k, need in (("criteria", "criterion_id"), ("mandatory_rules", "mandatory_rule_id")):
        rows = CFG.get(k) or []
        if not isinstance(rows, list) or not all(isinstance(x, dict) and isinstance(x.get(need), str) for x in rows):
            return [f"{k} phải là danh sách, mỗi mục có {need}"]
    if any(not isinstance(r.get("condition") or {}, dict) for r in CFG.get("mandatory_rules") or []):
        return ["mandatory_rules: condition phải là một object"]
    if any(not isinstance(CFG.get(k) or {}, dict) for k in ("band_thresholds", "approval")):
        return ["band_thresholds và approval phải là object"]
    errs = []
    crits = CFG.get("criteria") or []
    ids = [c.get("criterion_id") for c in crits]
    if not crits:
        errs.append("không có tiêu chí nào")
    if len(set(ids)) != len(ids):
        errs.append("criterion_id bị trùng")
    bad_w = [c.get("criterion_id") for c in crits if not number(c.get("weight_pct")) or not 0 <= c["weight_pct"] <= 100]
    if bad_w:
        errs.append(f"trọng số phải là số từ 0 đến 100: {bad_w}")
    else:
        total = sum(c["weight_pct"] for c in crits)
        if abs(total - 100) > 0.01:
            errs.append(f"tổng trọng số = {total}, phải bằng 100")
    for c in crits:
        if c.get("metric_type") not in METRIC_TYPES:
            errs.append(f"{c.get('criterion_id')}: metric_type lạ '{c.get('metric_type')}'")
        if (c.get("unknown_score_policy") or "neutral_partial") not in UNKNOWN_POLICIES:
            errs.append(f"{c.get('criterion_id')}: unknown_score_policy lạ '{c.get('unknown_score_policy')}', "
                        f"cần một trong {sorted(UNKNOWN_POLICIES)}")
        if not c.get("name") or not isinstance(c.get("expected_value"), dict) or not isinstance(c.get("evidence_required"), bool):
            errs.append(f"{c.get('criterion_id')}: cần name, expected_value và evidence_required (true/false)")
        if FORBIDDEN_CRITERIA.search(f"{c.get('name', '')} {c.get('criterion_id', '')}"):
            errs.append(f"{c.get('criterion_id')}: tiêu chí dựa trên thuộc tính được bảo vệ (SEP-2), không được phép")
    for r in CFG.get("mandatory_rules") or []:
        if r.get("linked_criterion_id") not in ids:
            errs.append(f"{r.get('mandatory_rule_id')}: linked_criterion_id không tồn tại")
        if r.get("failure_action") not in FAILURE_ACTIONS:
            errs.append(f"{r.get('mandatory_rule_id')}: failure_action lạ")
        if r.get("failure_action") == "score_penalty" and not r.get("penalty_pct"):
            errs.append(f"{r.get('mandatory_rule_id')}: score_penalty cần penalty_pct")
        cond = r.get("condition") or {}
        if cond.get("source") != "ai_finding" and not (cond.get("field") and cond.get("op") in OPS and "value" in cond):
            errs.append(f"{r.get('mandatory_rule_id')}: condition cần field, op ({', '.join(OPS)}) và value, hoặc source = ai_finding")
        if not r.get("description") or not r.get("unknown_treatment"):
            errs.append(f"{r.get('mandatory_rule_id')}: cần description và unknown_treatment")
    th = CFG.get("band_thresholds") or {}
    cuts = [th.get(b) for b in ("excellent", "strong", "good", "moderate")]
    if not all(number(x) for x in cuts) or cuts != sorted(cuts, reverse=True):
        errs.append("band_thresholds cần excellent ≥ strong ≥ good ≥ moderate")
    for k in ("requisition_id", "job_title", "scoring_template", "criteria_version", "engine_version", "mandatory_rules",
              "evidence_inference_cap", "hard_reject_ceiling"):
        if k not in CFG:
            errs.append(f"thiếu trường {k}")
    if require_approval and not (CFG.get("approval") or {}).get("approved_at"):
        errs.append("requisition chưa được recruiter duyệt (approval.approved_at trống)")
    return errs


def check_profile(cid: str) -> list:
    p = PROFILES.get(cid) if isinstance(PROFILES, dict) else None
    if p is None:
        return ["thiếu mục trong parsed_profiles.json"]
    if not isinstance(p, dict):
        return ["hồ sơ phải là một object"]
    errs = []
    skills = p.get("skills_normalized")
    if skills is not None and (not isinstance(skills, list) or not all(isinstance(s, str) for s in skills)):
        errs.append("skills_normalized phải là danh sách chữ")
    pc = p.get("parse_confidence")
    if not isinstance(pc, (int, float)) or not 0 <= pc <= 1:
        errs.append("parse_confidence phải là số từ 0 đến 1")
    if p.get("years_source") not in YEARS_SOURCES:
        errs.append(f"years_source phải thuộc {sorted(YEARS_SOURCES)}")
    for k, v in p.items():
        if k.endswith("_years") and v is not None and not isinstance(v, (int, float)):
            errs.append(f"{k} phải là số hoặc null")
    return errs

ALLOWED_TOP = {"candidate_id", "criterion_assessments", "mandatory_findings", "strengths", "weaknesses",
               "missing_requirements", "why_not_items", "recommendation", "recommendation_rationale",
               "model_confidence"}
FORBIDDEN_TOP = {"overall_score", "percentage", "rank", "decision"}
STATES = {"matched", "partially_matched", "not_matched", "unknown"}
PROVS = {"cv_explicit", "ai_inferred", "missing"}
CAPPED = {"ai_inferred": "chỉ có suy luận AI", "candidate_stated": "ứng viên tự nói khi gọi, chưa có chứng cứ"}
GROUNDING_FAIL_SHARE = 0.5
DEPTH = ("none", "mentioned", "dated", "owned", "proven")  # how strong the evidence is, weakest first
GROUPS = ("call_first", "call_clarify", "backup", "not_fit")
DEPTH_TYPES = ("experience", "technical_skills")
CONF_W = {"completeness": 0.30, "parse": 0.25, "evidence": 0.30, "consistency": 0.15}

def mask_strings(x, counter: list):
    """Every string in Claude's output with emails, phones, links and ID numbers masked (V3)."""
    if isinstance(x, dict):
        return {k: mask_strings(v, counter) for k, v in x.items()}
    if isinstance(x, list):
        return [mask_strings(v, counter) for v in x]
    return pii.mask_contacts(x, lambda cat, n=1: counter.append(cat)) if isinstance(x, str) else x


def norm(s: str) -> str:
    # NFC: PDF text layers often store Vietnamese diacritics in a different Unicode form than typed quotes
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


# ---------------------------------------------------------------- validation (04 §4.2)
def depth_problem(a: dict, crit: dict) -> str | None:
    """What is wrong with the evidence levels of one criterion, from a CV or a call. Formulas without them don't look."""
    if not FORMULA.get("evidence") or crit["metric_type"] not in DEPTH_TYPES:
        return None
    rows = a.get("depth") or []
    if not isinstance(rows, list) or not all(isinstance(d, dict) for d in rows):
        return "depth phải là danh sách"
    known = [item for item, _ in required_items(crit, {})]
    for d in rows:
        if d.get("level") not in DEPTH or not (d.get("last_used") is None or number(d["last_used"])):
            return f"depth sai level hoặc last_used: {d.get('item')}"
        if d.get("item") not in known:
            return f"depth có item lạ {d.get('item')!r}, cần đúng một trong {known}"
    return None


def shape_problem(a: dict) -> str | None:
    """The parts the report needs, so one malformed analysis fails alone instead of stopping the whole run."""
    for k in ("strengths", "weaknesses", "missing_requirements", "why_not_items", "mandatory_findings"):
        if not isinstance(a.get(k), list) or not all(isinstance(x, dict) for x in a[k]):
            return f"{k} phải là danh sách các object"
    need = {"strengths": ("text", "provenance"), "weaknesses": ("text", "provenance"), "why_not_items": ("text", "type"),
            "missing_requirements": ("requirement", "note", "provenance"), "mandatory_findings": ("rule_id", "status", "note")}
    for k, fields in need.items():
        for x in a[k]:
            if any(not isinstance(x.get(f), str) for f in fields) or x.get("provenance", "missing") not in PROVS or x.get("status", "met") not in RULE_ST_VI:
                return f"{k}: cần {', '.join(fields)} đúng giá trị cho phép"
    for c in a["criterion_assessments"]:
        for ev in c["evidence"]:
            if not isinstance(ev.get("quote"), str) or ev.get("provenance") not in PROVS:
                return f"{c['criterion_id']}: mỗi bằng chứng cần quote và provenance ({', '.join(sorted(PROVS))})"
            if not isinstance(ev.get("location_hint"), str):  # only says where to look
                ev["location_hint"] = "Không ghi vị trí"
    if a.get("recommendation") not in REC_VI or a.get("model_confidence") not in LEVEL_VI or not isinstance(a.get("recommendation_rationale"), str):
        return f"recommendation ({', '.join(REC_VI)}), recommendation_rationale hoặc model_confidence ({', '.join(LEVEL_VI)}) sai"
    return None


def validate(analysis: dict, ai_cv: str):
    log = []
    keys = set(analysis)
    if keys & FORBIDDEN_TOP:
        return None, [f"V2 schema_failed: có trường điểm bị cấm {sorted(keys & FORBIDDEN_TOP)}"]
    if keys - ALLOWED_TOP:
        return None, [f"V2 schema_failed: trường lạ {sorted(keys - ALLOWED_TOP)}"]
    crit_ids = {c["criterion_id"] for c in CFG["criteria"]}
    got = {a["criterion_id"] for a in analysis["criterion_assessments"]}
    if got != crit_ids:
        return None, [f"V2 schema_failed: thiếu/thừa tiêu chí {sorted(crit_ids ^ got)}"]
    for a in analysis["criterion_assessments"]:
        if a["match_state"] not in STATES or a["provenance"] not in PROVS:
            return None, [f"V2 schema_failed: giá trị enum sai ở {a['criterion_id']}"]
    if why := shape_problem(analysis):
        return None, [f"V2 schema_failed: {why}"]
    by_crit = {c["criterion_id"]: c for c in CFG["criteria"]}
    for a in analysis["criterion_assessments"]:
        if why := depth_problem(a, by_crit[a["criterion_id"]]):
            return None, [f"V2 schema_failed: {a['criterion_id']}: {why}"]
        if (FORMULA.get("evidence") and by_crit[a["criterion_id"]]["metric_type"] in DEPTH_TYPES and not a.get("depth")
                and a["match_state"] in ("matched", "partially_matched")):
            return None, [f"V2 schema_failed: công thức này cần `depth` ở {a['criterion_id']} (analysis-contract.md); đọc lại CV và bổ sung"]
    log.append("V2 schema: đạt")

    if analysis.get("candidate_id") is not None and not str(analysis["candidate_id"]).startswith("CAND-"):
        return None, ["V2 schema_failed: candidate_id không phải mã ẩn danh CAND-…"]
    text = json.dumps(analysis, ensure_ascii=False)
    masked: list = []
    a2 = mask_strings(analysis, masked)
    hits = len(masked)
    if any(pii.name_regex(n).search(text) for n in VAULT_NAMES):
        return None, ["V3 pii_detected: output AI chứa tên thật của ứng viên, không lưu"]
    log.append("V3 quét lại PII trong output: sạch" if not hits else f"V3 quét lại PII: phát hiện {hits} chỗ, đã che")

    cv_n = norm(ai_cv)
    total = stripped = 0
    for a in a2["criterion_assessments"]:
        kept = []
        for ev in a["evidence"]:
            total += 1
            if len(norm(ev["quote"])) >= 2 and norm(ev["quote"]) in cv_n:
                kept.append(ev)
            else:
                stripped += 1
                log.append(f"V4 grounding: trích dẫn không có trong CV ở {a['criterion_id']} → đã loại: \"{ev['quote']}\"")
        a["evidence"] = kept
        for d in a.get("depth") or []:
            if norm(d.get("quote") or "") not in cv_n or not norm(d.get("quote") or ""):
                log.append(f"V4 grounding: mức bằng chứng của \"{d['item']}\" không có trích dẫn trong CV → chỉ tính là có nhắc")
                d.update(level="mentioned", quote="", last_used=None)
        if not kept and a["match_state"] != "unknown":
            log.append(f"V4 grounding: {a['criterion_id']} không còn bằng chứng → hạ xuống unknown")
            a["match_state"], a["provenance"] = "unknown", "missing"
            a["assessment"] = "Bằng chứng do AI đưa ra không tìm thấy trong CV; coi như chưa có thông tin."
    if total and stripped / total > GROUNDING_FAIL_SHARE:
        return None, log + [f"V4 grounding_failed: {stripped}/{total} trích dẫn không có trong CV"]
    log.append(f"V4 grounding: {total - stripped}/{total} trích dẫn khớp CV")
    return a2, log


def merge_call(cid: str, analysis: dict, prof: dict, log: list):
    """(analysis, profile, call record) with the screening call merged in, or None if there is no call."""
    ap, np = calls.analysis_path(ROOT, cid), calls.masked_path(ROOT, cid)
    if not ap.exists():
        return None
    if not np.exists():
        raise ValueError("chưa có bản ghi chú đã ẩn danh; chạy `calls`")
    masked: list = []
    call = mask_strings(json.loads(ap.read_text(encoding="utf-8")), masked)
    if any(pii.name_regex(n).search(json.dumps(call, ensure_ascii=False)) for n in VAULT_NAMES):
        raise ValueError("output AI chứa tên thật của ứng viên")
    by_crit = {c["criterion_id"]: c for c in CFG["criteria"]}
    for u in call.get("criterion_updates") or []:
        if u.get("criterion_id") in by_crit and (why := depth_problem(u, by_crit[u["criterion_id"]])):
            raise ValueError(f"{u['criterion_id']}: {why}")
    a2, p2, rec, clog = calls.merge(analysis, prof, call, np.read_text(encoding="utf-8"), norm)
    log.extend(clog)
    log.append(f"Cuộc gọi: cập nhật {len(rec['applied'])} mục, {len(rec['conflicts'])} chỗ mâu thuẫn với CV")
    return a2, p2, rec


# ---------------------------------------------------------------- scoring (03 §4)
def partial_ratio(crit, prof):
    ev = crit["expected_value"]
    if crit["metric_type"] == "experience":
        # expected_value: {"min_<x>_years": N, ...} ↔ profile: {"<x>_years": n}; ratio = mean of min(1, n/N)
        keys = [(k, k[4:]) for k in ev if k.startswith("min_") and k.endswith("_years") and ev[k]]
        if keys and any(prof.get(pk) is not None for _, pk in keys):
            r = sum(min(1, (prof.get(pk) or 0) / ev[k]) for k, pk in keys) / len(keys)
            return r, f"tỉ lệ đạt ngưỡng năm = {r:.2f}"
    if crit["metric_type"] == "technical_skills" and ev.get("skills"):
        have = set(prof.get("skills_normalized") or [])
        hit = [s for s in ev["skills"] if s in have]
        return len(hit) / len(ev["skills"]), f"{len(hit)}/{len(ev['skills'])} kỹ năng yêu cầu"
    return 0.5, "mức partial mặc định"


def excess_ratio(crit, prof):
    """For a matched experience criterion: how far above the threshold, 0..1 of the full bonus."""
    ev, full = crit["expected_value"], FORMULA["matched"]["full_bonus_at_excess_ratio"]
    keys = [(k, k[4:]) for k in ev if k.startswith("min_") and k.endswith("_years") and ev[k]]
    vals = [(prof.get(pk), ev[k]) for k, pk in keys if prof.get(pk) is not None]
    if not vals:
        return None
    return sum(min(1, max(0, (n - need) / need) / full) for n, need in vals) / len(vals)


def unknown_policy(crit):
    # an explicit per-criterion policy in requisition.json wins; "neutral_partial" leaves it to the formula
    return UNKNOWN_POLICIES.get(crit.get("unknown_score_policy") or "neutral_partial") or FORMULA["unknown"]["policy"]


def required_items(crit, prof) -> list:
    """[(item, share of the requirement met)] that evidence levels are given for."""
    ev = crit["expected_value"]
    if crit["metric_type"] == "technical_skills":
        return [(x, 1.0) for x in ev.get("skills") or []]
    return [(k[4:], min(1.0, (prof.get(k[4:]) or 0) / ev[k])) for k in ev if k.startswith("min_") and k.endswith("_years") and ev[k]]


def depth_score(crit, a, prof):
    """(raw score, levels per required item): each item is worth what its strongest evidence shows."""
    pts = {"none": 0.0, "absent": FORMULA["unknown"]["neutral_value"], **FORMULA["evidence"]}
    have, rows, total = set(prof.get("skills_normalized") or []), [], 0.0
    items = required_items(crit, prof)
    for item, share in items:
        found = [d for d in a.get("depth") or [] if d["item"] == item]
        d = max(found, key=lambda x: DEPTH.index(x["level"]), default=None)
        level = d["level"] if d else "mentioned" if item in have or crit["metric_type"] == "experience" else "absent"
        p = pts[level]
        if d and d.get("stated") and crit["evidence_required"]:  # said on the call, no proof yet
            p = min(p, CFG["evidence_inference_cap"])
        total += p * share
        rows.append({"item": item, "level": level, "last_used": (d or {}).get("last_used"), "quote": (d or {}).get("quote", "")})
    return round(total / len(items), 2) if items else None, rows


def scored_criteria() -> list:
    """The criteria that make up the score, weights adding to 100. Location drops out when the formula keeps logistics apart."""
    crits = CFG["criteria"]
    if not FORMULA.get("logistics_separate"):
        return crits
    keep = [c for c in crits if c["metric_type"] != "location"]
    total = sum(c["weight_pct"] for c in keep)
    return [{**c, "weight_pct": round(100 * c["weight_pct"] / total, 4)} for c in keep] if total else crits


def group_of(final, best, status, needs_review, ask_first, rules_open):
    """Whom to call first. A call is for clarifying only when the best possible outcome would reach the first group.
    Same rule as groupOf() in assets/report.html."""
    g = FORMULA["groups"]
    if status == "failed_hard":
        return "not_fit"
    if needs_review and best >= g["call_first_min"] or final >= g["call_first_min"] and (ask_first or rules_open):
        return "call_clarify"
    return "call_first" if final >= g["call_first_min"] else "backup" if final >= g["backup_min"] else "not_fit"


def raw_score(crit, a, prof):
    state, notes, F = a["match_state"], [], FORMULA
    m, p = F["matched"], F["partial"]
    if F.get("evidence") and crit["metric_type"] in DEPTH_TYPES and state in ("matched", "partially_matched"):
        raw, rows = depth_score(crit, a, prof)
        if raw is not None:
            notes.append("theo bằng chứng: " + "; ".join(labels.depth(d) for d in rows))
            if a["provenance"] == "ai_inferred" and crit["evidence_required"] and raw > CFG["evidence_inference_cap"]:
                raw = float(CFG["evidence_inference_cap"])
                notes.append(f"{CAPPED['ai_inferred']} → giới hạn {raw:g}")
            return raw, notes
    if state == "matched":
        raw = float(m["base"] + m["max_bonus"])
        if crit["metric_type"] == "experience" and m["experience_scale"] == "above_threshold":
            x = excess_ratio(crit, prof)
            if x is None:
                raw = float(m["base"])
                notes.append(f"đạt, không có số năm để tính phần vượt ngưỡng → {m['base']:g}")
            else:
                raw = round(m["base"] + m["max_bonus"] * x, 2)
                notes.append(f"đạt = {m['base']:g} + {m['max_bonus']:g}×mức vượt ngưỡng ({x:.2f})")
        elif crit["metric_type"] == "experience":
            raw = float(m["base"])
    elif state == "not_matched":
        raw = 0.0
    elif state == "unknown":
        pol = unknown_policy(crit)
        raw = float(F["unknown"]["neutral_value"]) if pol == "neutral" else 0.0
        notes.append({"neutral": f"chưa rõ → trung tính {raw:g}", "zero": "chưa rõ → 0",
                      "exclude": "chưa rõ → bỏ khỏi phép tính"}[pol])
    else:
        r, why = partial_ratio(crit, prof)
        raw = round(p["min"] + (p["max"] - p["min"]) * r, 2)
        notes.append(f"đạt một phần = {p['min']:g} + {p['max'] - p['min']:g}×tỉ lệ ({why})")
    if crit["evidence_required"] and a["provenance"] in CAPPED and raw > CFG["evidence_inference_cap"]:
        raw = float(CFG["evidence_inference_cap"])
        notes.append(f"{CAPPED[a['provenance']]} → giới hạn {CFG['evidence_inference_cap']}")
    return raw, notes


def eval_rule(rule, prof, findings):
    cond = rule["condition"]
    if cond.get("source") == "ai_finding":
        f = findings.get(rule["mandatory_rule_id"])
        st = f["status"] if f else "unknown"
        note = f["note"] if f else "AI không báo cáo"
    else:
        v = prof.get(cond["field"])
        if v is None:
            st, note = "unknown", f"thiếu dữ liệu {cond['field']}"
        else:
            ok = OPS[cond["op"]](v, cond["value"])
            st, note = ("met" if ok else "not_met"), f"{cond['field']} = {v} (yêu cầu {cond['op']} {cond['value']})"
    if st == "met":
        outcome = "passed"
    elif st == "unknown" and rule["unknown_treatment"] == "treat_as_warning":
        outcome = "warning"
    else:
        outcome = {"hard_reject": "failed_hard", "score_penalty": "failed_penalty", "warning_only": "warning"}[rule["failure_action"]]
    return {"rule_id": rule["mandatory_rule_id"], "description": rule["description"], "status": st,
            "outcome": outcome, "failure_action": rule["failure_action"], "note": note}


def band_of(score, th):
    for b in ("excellent", "strong", "good", "moderate"):
        if score >= th[b]:
            return b
    return "low"


def compute(cand_id, analysis, prof, thresholds=None):
    th = thresholds or CFG["band_thresholds"]
    F = FORMULA
    by_id = {a["criterion_id"]: a for a in analysis["criterion_assessments"]}
    crits = scored_criteria()
    excluded = {c["criterion_id"] for c in crits
                if by_id[c["criterion_id"]]["match_state"] == "unknown" and unknown_policy(c) == "exclude"}
    known_w = sum(c["weight_pct"] for c in crits if by_id[c["criterion_id"]]["match_state"] != "unknown")
    # "exclude" re-normalises over the criteria that stay in; one set to "zero" stays in and counts 0
    denom = 100 - sum(c["weight_pct"] for c in crits if c["criterion_id"] in excluded)
    items, base, lo, hi = [], 0.0, 0.0, 0.0
    for c in crits:
        a = by_id[c["criterion_id"]]
        raw, notes = raw_score(c, a, prof)
        w = 0 if c["criterion_id"] in excluded else c["weight_pct"]
        contrib = round(raw * w / denom, 4) if denom else 0.0
        base += contrib
        if a["match_state"] == "unknown":
            hi += c["weight_pct"]
        else:
            lo += raw * c["weight_pct"] / 100
            hi += raw * c["weight_pct"] / 100
        items.append({"criterion_id": c["criterion_id"], "name": c["name"], "weight_pct": round(c["weight_pct"], 1),
                      "match_state": a["match_state"], "provenance": a["provenance"], "raw_score": raw,
                      "weighted_contribution": round(contrib, 2), "assessment": a["assessment"],
                      "evidence": a["evidence"], "notes": notes})
        if F.get("evidence") and c["metric_type"] in DEPTH_TYPES and a["match_state"] in ("matched", "partially_matched"):
            items[-1]["depth"] = depth_score(c, a, prof)[1]
    base = round(base, 2)

    findings = {f["rule_id"]: f for f in analysis["mandatory_findings"]}
    mf = [eval_rule(r, prof, findings) for r in CFG["mandatory_rules"]]
    final = base
    review = []
    for r, f in zip(CFG["mandatory_rules"], mf):
        if f["outcome"] == "failed_penalty":
            if F["score_penalty"]["enabled"]:
                cut = 1 - r["penalty_pct"] / 100
                final, lo, hi = final * cut, lo * cut, hi * cut
                f["effect"] = f"điểm × (1 − {r['penalty_pct']}%)"
            else:
                f["outcome"] = "warning"
                f["effect"] = "công thức đang dùng không trừ điểm; chỉ cảnh báo"
        if r["failure_action"] == "hard_reject" and f["status"] == "unknown" and F["unknown_hard_rule"] == "needs_review":
            review.append(f"chưa xác minh được yêu cầu bắt buộc: {r['description']}")
    for f in mf:
        if f["outcome"] == "failed_hard":
            final = min(final, CFG["hard_reject_ceiling"])
            lo, hi = min(lo, CFG["hard_reject_ceiling"]), min(hi, CFG["hard_reject_ceiling"])
            f["effect"] = f"điểm bị chặn trần {CFG['hard_reject_ceiling']}"
    final = round(final, 2)
    order = ["failed_hard", "failed_penalty", "warning", "passed"]
    m_status = next((s for s in order if any(f["outcome"] == s for f in mf)), "passed")

    n_known = sum(i["match_state"] != "unknown" for i in items)
    known_pct = 100 * n_known / len(items)
    t = F["thin_cv"]
    thin = t["enabled"] and (known_pct < t["min_known_criteria_pct"] or known_w < t["min_known_weight_pct"])
    if thin:
        review.insert(0, f"CV ít thông tin: {n_known}/{len(items)} tiêu chí, {known_w:g}% trọng số có dữ liệu")
    needs_review = bool(review) and m_status != "failed_hard"
    has_unknown = n_known < len(items)
    lo, hi = round(lo, 2), round(hi, 2)
    score_range = [lo, hi] if F["unknown"]["show_range"] and has_unknown and hi > lo else None

    scored = [i for i in items if i["match_state"] != "unknown"]
    explicit = [i for i in scored if i["provenance"] == "cv_explicit"]
    coverage = round(100 * len(explicit) / len(scored), 1) if scored else 0.0
    comp = {"field_completeness": round(len(scored) / len(items), 3),
            "parse_quality": prof["parse_confidence"],
            "evidence_directness": round(len(explicit) / len(scored), 3) if scored else 0.0,
            "source_consistency": 1.0}
    conf = round(100 * (CONF_W["completeness"] * comp["field_completeness"] + CONF_W["parse"] * comp["parse_quality"]
                        + CONF_W["evidence"] * comp["evidence_directness"] + CONF_W["consistency"] * comp["source_consistency"]))
    level = "high" if conf >= 80 else "medium" if conf >= 55 else "low"
    if thin:
        level = "low"  # pilot finding #2: a thin CV must never read as medium/high confidence
    reasons = []
    if comp["field_completeness"] < 0.7:
        reasons.append(f"CV thiếu thông tin ({len(items) - len(scored)}/{len(items)} tiêu chí không có dữ liệu)")
    if comp["parse_quality"] < 0.7:
        reasons.append("chất lượng đọc/OCR thấp")
    if prof.get("years_source") != "dates":
        reasons.append("thiếu mốc thời gian làm việc, số năm chỉ là tự khai")

    extra = {}
    if F.get("logistics_separate"):
        ids = {c["criterion_id"] for c in crits}
        extra["logistics"] = [{"criterion_id": c["criterion_id"], "name": c["name"], "match_state": by_id[c["criterion_id"]]["match_state"],
                               "assessment": by_id[c["criterion_id"]]["assessment"], "evidence": by_id[c["criterion_id"]]["evidence"]}
                              for c in CFG["criteria"] if c["criterion_id"] not in ids]
    if F.get("groups"):
        extra["ask_first"] = any(x["match_state"] != "matched" for x in extra.get("logistics") or [])
        extra["rules_open"] = any(f["status"] == "unknown" for f in mf)
        extra["group"] = group_of(final, hi, m_status, needs_review, extra["ask_first"], extra["rules_open"])
    known_w = round(known_w, 1)

    return {**extra, "candidate_id": cand_id, "requisition_id": CFG["requisition_id"], "criteria_version": CFG["criteria_version"],
            "engine_version": CFG["engine_version"], "formula": f"{F['formula_id']}@{F['version']}",
            "base_score": base, "overall_score": final, "score_range": score_range,
            "band": "needs_review" if needs_review else band_of(final, th), "score_band": band_of(final, th),
            "needs_review": needs_review, "review_reasons": review,
            "known_criteria": f"{n_known}/{len(items)}", "known_weight_pct": known_w,
            "mandatory_status": m_status, "mandatory_findings": mf,
            "confidence_score": conf, "confidence_level": level, "confidence_components": comp,
            "confidence_reasons": reasons, "evidence_coverage_pct": coverage, "breakdown": items,
            "is_stale": False, "override": None}


# ---------------------------------------------------------------- invariants (03 §12)
def check_invariants(score, analysis, prof):
    out = []
    s = round(sum(i["weighted_contribution"] for i in score["breakdown"]), 2)
    out.append(("T-1 tổng đóng góp = base_score", abs(s - score["base_score"]) <= max(0.01, 0.005 * len(score["breakdown"]) + 0.001)))
    explained = score["overall_score"] == score["base_score"] or any("effect" in f for f in score["mandatory_findings"])
    out.append(("T-2 chênh lệch base→final có lý do", explained))
    again = compute(score["candidate_id"], analysis, prof)
    out.append(("T-3 chạy lại ra kết quả giống hệt", json.dumps(again, sort_keys=True) == json.dumps(score, sort_keys=True)))
    out.append(("T-4 mỗi tiêu chí có bằng chứng hoặc unknown",
                all(i["evidence"] or i["match_state"] == "unknown" for i in score["breakdown"])))
    alt = compute(score["candidate_id"], analysis, prof, {"excellent": 95, "strong": 85, "good": 75, "moderate": 65})
    out.append(("T-7 đổi ngưỡng band không đổi điểm", alt["overall_score"] == score["overall_score"]))
    return out


# ---------------------------------------------------------------- report (VN)
BAND_VI = {"excellent": "Xuất sắc", "strong": "Mạnh", "good": "Tốt", "moderate": "Trung bình", "low": "Thấp",
           "needs_review": "Cần xem xét"}
LEVEL_VI = {"high": "Cao", "medium": "Trung bình", "low": "Thấp"}
PROV_VI = {"cv_explicit": "📄 Có trong CV", "ai_inferred": "🤖 AI suy luận", "missing": "∅ Không có thông tin",
           "candidate_stated": "📞 Ứng viên nói khi gọi"}
STATE_VI = {"matched": "✅ Đạt", "partially_matched": "◐ Đạt một phần", "not_matched": "❌ Không đạt", "unknown": "❔ Chưa rõ"}
MSTAT_VI = {"passed": "Đạt", "warning": "⚠ Cảnh báo", "failed_penalty": "✕ Không đạt (trừ điểm)", "failed_hard": "⛔ Không đạt (loại cứng)"}
RULE_ST_VI = {"met": "Đạt", "not_met": "Không đạt", "unknown": "Chưa rõ"}
REC_VI = {"proceed": "Nên mời phỏng vấn", "review": "Cần xem xét thêm", "reject_suggested": "Đề xuất loại"}


def fmt(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def fmt_score(r):
    rg = r.get("score_range")
    return f"{fmt(r['overall_score'])} ({fmt(rg[0])}–{fmt(rg[1])})" if rg else fmt(r["overall_score"])


def build_report(results, ranking, val_logs, inv_logs, privacy):
    L = []
    w = L.append
    w(f"# Báo cáo chấm điểm ứng viên · {CFG['job_title']}")
    w("")
    w(CFG.get("report_note", DEFAULT_REPORT_NOTE))
    w("")
    w(f"- **Mã yêu cầu:** {CFG['requisition_id']} · **Mẫu chấm điểm:** {CFG['scoring_template']} · **criteria_version:** {CFG['criteria_version']} · **engine:** {CFG['engine_version']}")
    w(f"- **Công thức chấm điểm:** {FORMULA['label']} (`{FORMULA['formula_id']}@{FORMULA['version']}`)")
    w(f"- **Số CV:** {len(results)} · **Ngưỡng band:** Xuất sắc ≥{CFG['band_thresholds']['excellent']}, Mạnh ≥{CFG['band_thresholds']['strong']}, Tốt ≥{CFG['band_thresholds']['good']}, Trung bình ≥{CFG['band_thresholds']['moderate']}")
    w("- Điểm do engine tính, Claude chỉ đánh giá bằng chứng. Khuyến nghị chỉ mang tính tham khảo; quyết định cuối cùng thuộc về recruiter.")
    w("")

    # batch summary
    w("## 1. Tóm tắt đợt")
    w("")
    names, by, head = (labels.table("group"), "group", "Nhóm") if FORMULA.get("groups") else (BAND_VI, "band", "Band")
    counts = {b: sum(1 for r in results.values() if r[by] == b) for b in names}
    w(f"| {head} | Số ứng viên |")
    w("|---|---:|")
    for b, n in counts.items():
        w(f"| {names[b]} | {n} |")
    w(f"| **Tổng** | **{sum(counts.values())}** |")
    w("")
    n = len(results)
    common_s, common_g = [], []
    for c in scored_criteria():
        states = [next(i for i in r["breakdown"] if i["criterion_id"] == c["criterion_id"])["match_state"] for r in results.values()]
        if states.count("matched") / n >= 0.6:
            common_s.append(f"{c['name']} ({states.count('matched')}/{n} đạt)")
        gap = sum(s != "matched" for s in states)
        if gap / n >= 0.6:
            common_g.append(f"{c['name']} ({gap}/{n} chưa đạt đủ hoặc chưa rõ)")
    w("**Điểm mạnh chung** (tính từ trạng thái tiêu chí, ≥60% ứng viên đạt): " + ("; ".join(common_s) or "không có"))
    w("")
    w("**Khoảng trống chung** (≥60% ứng viên chưa đạt đủ hoặc chưa rõ): " + ("; ".join(common_g) or "không có"))
    w("")

    w("## 2. Bảng xếp hạng")
    w("")
    w(f"| Hạng | Ứng viên | Điểm (khoảng) | {head} | Tiêu chí có dữ liệu | Độ tin cậy | Độ phủ bằng chứng | Yêu cầu bắt buộc | Khuyến nghị (tham khảo) |")
    w("|---:|---|---:|---|---:|---|---:|---|---|")
    for k, cid in enumerate(ranking, 1):
        r = results[cid]
        w(f"| {k} | {cid} | **{fmt_score(r)}** | {names[r[by]]} | {r['known_criteria']} | {LEVEL_VI[r['confidence_level']]} ({r['confidence_score']}) | {fmt(r['evidence_coverage_pct'])}% | {MSTAT_VI[r['mandatory_status']]} | {REC_VI[r['_analysis']['recommendation']]} |")
    w("")
    if any(r.get("group") for r in results.values()):
        w("Trong cùng một nhóm, chênh vài điểm coi như ngang nhau.")
        w("")
    order_note = (" Ứng viên \"Cần xem xét\" (CV ít thông tin hoặc yêu cầu bắt buộc chưa xác minh) xếp sau người đã đủ thông tin; điểm của họ không bị trừ."
                  if FORMULA["needs_review_ranked_after_verified"] else "")
    w("Ứng viên bị loại cứng luôn xếp dưới các ứng viên còn lại, nhưng vẫn hiển thị kèm lý do (SPEC-SCORE-002)." + order_note
      + " Ứng viên bằng điểm được xếp theo độ phủ bằng chứng, rồi đến độ tin cậy.")
    if any(r.get("score_range") for r in results.values()):
        w("")
        w("Khoảng điểm: thấp nhất nếu mọi tiêu chí chưa rõ đều 0, cao nhất nếu đều đạt 100. Khoảng càng rộng thì điểm càng chưa chắc.")
    w("")

    w("### So sánh theo tiêu chí (điểm đóng góp / trọng số)")
    w("")
    w("| Tiêu chí | Trọng số | " + " | ".join(ranking) + " |")
    w("|---|---:|" + "---:|" * len(ranking))
    for c in scored_criteria():
        cells = []
        for cid in ranking:
            i = next(x for x in results[cid]["breakdown"] if x["criterion_id"] == c["criterion_id"])
            mark = " ❔" if i["match_state"] == "unknown" else (" 🤖" if i["provenance"] == "ai_inferred" else "")
            cells.append(f"{fmt(i['weighted_contribution'])}{mark}")
        w(f"| {c['name']} | {round(c['weight_pct'], 1)}% | " + " | ".join(cells) + " |")
    w("")
    unk_txt = {"neutral": f"tính giá trị trung tính {FORMULA['unknown']['neutral_value']:g}", "zero": "tính 0",
               "exclude": "bỏ khỏi phép tính"}[FORMULA["unknown"]["policy"]]
    w(f"❔ = chưa có thông tin, {unk_txt} và không tính vào độ phủ · 🤖 = chỉ có suy luận của AI")
    w("")

    w("## 3. Chi tiết từng ứng viên")
    for k, cid in enumerate(ranking, 1):
        r, a = results[cid], results[cid]["_analysis"]
        w("")
        w(f"### {k}. {cid} · {fmt_score(r)}/100 · {names[r[by]]}")
        w("")
        if r["needs_review"]:
            w(f"**Cần xem xét** (điểm không bị trừ; band theo điểm là {BAND_VI[r['score_band']]}): " + "; ".join(r["review_reasons"]) + ".")
            w("")
        w(f"**Tiêu chí có dữ liệu:** {r['known_criteria']} ({fmt(r['known_weight_pct'])}% trọng số) · **Độ tin cậy:** {LEVEL_VI[r['confidence_level']]} ({r['confidence_score']}) · **Độ phủ bằng chứng:** {fmt(r['evidence_coverage_pct'])}% · **Yêu cầu bắt buộc:** {MSTAT_VI[r['mandatory_status']]}")
        if r["confidence_reasons"]:
            w("")
            w("Lý do độ tin cậy chưa cao: " + "; ".join(r["confidence_reasons"]) + ".")
        if r.get("call"):
            b = r["before_call"]
            w("")
            w(f"**Sau cuộc gọi sàng lọc:** {fmt_score(b)} → {fmt_score(r)}, tiêu chí có dữ liệu {b['known_criteria']} → {r['known_criteria']}.")
            for x in r["call"]["conflicts"]:
                w(f"- ⚠️ Cuộc gọi khác với CV ở {x.get('criterion_id') or x.get('rule_id') or x.get('field')}: "
                  f"CV là {x['cv_state']}, ứng viên nói {x['call_state']} (\"{x['quote']}\"). Điểm giữ theo CV; cần người kiểm tra.")
            for key, label in calls.LOGISTICS:
                if key in r["call"]["logistics"]:
                    w(f"- {label} (không tính điểm): {r['call']['logistics'][key]}")
        for x in r.get("logistics") or []:
            if x["match_state"] != "matched":
                w("")
                w(f"**Hỏi trước (không tính điểm):** {x['name']}: {x['assessment']}")
        if r["base_score"] != r["overall_score"]:
            w("")
            w(f"Điểm trước khi áp dụng luật bắt buộc: {fmt(r['base_score'])} → điểm cuối: {fmt(r['overall_score'])}.")
        w("")
        w("| Tiêu chí | Trọng số | Trạng thái | Nguồn | Điểm thô | Đóng góp | Ghi chú |")
        w("|---|---:|---|---|---:|---:|---|")
        for i in r["breakdown"]:
            w(f"| {i['name']} | {i['weight_pct']}% | {STATE_VI[i['match_state']]} | {PROV_VI[i['provenance']]} | {fmt(i['raw_score'])} | {fmt(i['weighted_contribution'])} | {'; '.join(i['notes'])} |")
        w(f"| **Tổng** | 100% | | | | **{fmt(r['base_score'])}** | |")
        w("")
        w("**Yêu cầu bắt buộc**")
        w("")
        for f in r["mandatory_findings"]:
            eff = f" → {f['effect']}" if "effect" in f else ""
            w(f"- {f['description']}: **{RULE_ST_VI[f['status']]}** ({MSTAT_VI[f['outcome']]}) · {f['note']}{eff}")
        w("")
        w("**Bằng chứng**")
        w("")
        for i in r["breakdown"]:
            for ev in i["evidence"]:
                w(f"- *{i['name']}* · {PROV_VI[ev['provenance']]} · {ev['location_hint']}: \"{ev['quote']}\"")
        w("")
        w("**Vì sao phù hợp**")
        w("")
        for s in a["strengths"] or [{"text": "Không có điểm mạnh nào được ghi nhận với bằng chứng trực tiếp.", "provenance": "missing"}]:
            w(f"- {s['text']} ({PROV_VI[s['provenance']]})")
        w("")
        w("**Khoảng trống**")
        w("")
        gaps = [f"- Không đạt: {i['name']}: {i['assessment']}" for i in r["breakdown"] if i["match_state"] == "not_matched"]
        gaps += [f"- Điểm yếu có bằng chứng: {x['text']} ({PROV_VI[x['provenance']]})" for x in a["weaknesses"]]
        gaps += [f"- Chưa có thông tin (cần xác nhận, không phải điểm trừ): {m['requirement']}: {m['note']}" for m in a["missing_requirements"] if m["provenance"] == "missing"]
        w("\n".join(gaps) if gaps else "- Không có")
        w("")
        w("**Vì sao CHƯA nên chọn ngay (Why NOT)**")
        w("")
        for x in a["why_not_items"]:
            tag = "Cần xác minh" if x["type"] == "validation_needed" else "Lo ngại có bằng chứng"
            w(f"- [{tag}] {x['text']}")
        w("")
        w(f"**Khuyến nghị (tham khảo, không phải quyết định):** {REC_VI[a['recommendation']]}. {a['recommendation_rationale']} *(Mức tự tin của model: {LEVEL_VI[a['model_confidence']]})*")

    w("")
    w("## 4. Nhật ký kiểm tra")
    w("")
    w("| Ứng viên | Privacy Gate | Kiểm tra output AI | Bất biến engine |")
    w("|---|---|---|---|")
    for cid in ranking:
        p = privacy[cid]
        pg = f"{p['ai_processing']}, đã che {p['pii_removed']} mục ({', '.join(p['pii_categories_detected'])})"
        va = "<br>".join(val_logs[cid])
        iv = "<br>".join(f"{'✅' if ok else '❌'} {name}" for name, ok in inv_logs[cid])
        w(f"| {cid} | {pg} | {va} | {iv} |")
    w("")
    return "\n".join(L) + "\n"


def resolve_formula(require_confirmed: bool, override: dict | None = None, refresh: bool = False):
    """Formula for this run: the run's own snapshot (03-config/formula.json) if it has one, else the
    user's active formula, which must be confirmed. Returns (formula, problems, source)."""
    import formula as fm  # local import: the pilot wrapper loads this module without the CLI
    snap = run_formula_path()
    if override is not None:
        f, src = override, "chỉ định khi chạy"
    elif snap.exists() and not refresh:
        f, src = json.loads(snap.read_text(encoding="utf-8")), "đã lưu trong run (03-config/formula.json)"
    else:
        f, confirmed = fm.active()
        src = "công thức đang dùng của người dùng"
        if require_confirmed and not confirmed:
            return f, [f"người dùng chưa xác nhận công thức {fm.ref_of(f)}: chạy `formula show`, đọc cho họ, "
                       "rồi `formula accept` khi họ đồng ý"], src
    errs = fm.validate(f)
    return f, [f"formula: {e}" for e in errs], src


@contextlib.contextmanager
def scored_copy(run: Path, f: dict):
    """(copy, ranking, problems, {id: score}) of a run scored with formula `f` in a temporary folder. The run stays as it is."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp) / run.name
        for sub in ("02-anonymized", "03-config", "04-ai-analysis"):
            shutil.copytree(run / sub, t / sub)
        for rel in ("01-input/identity_vault.json", "06-output/decisions.jsonl"):
            (t / rel).parent.mkdir(exist_ok=True)
            if (run / rel).exists():
                shutil.copyfile(run / rel, t / rel)
        (t / "03-config" / "formula.json").write_text(json.dumps(f, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ranking, problems = main(t, require_approval=False, formula=f)
        yield t, ranking, problems, {c: json.loads((OUT_SCORES / f"{c}.score.json").read_text(encoding="utf-8")) for c in ranking}


def main(run_dir, require_approval=True, formula=None, refresh_formula=False):
    """Score every analysed candidate in run_dir. Returns (ranking, problems)."""
    load(run_dir)
    problems = check_config(require_approval)
    if problems:
        return [], [f"requisition.json: {e}" for e in problems]
    f, fproblems, src = resolve_formula(require_approval, formula, refresh_formula)
    if fproblems:
        return [], fproblems
    set_formula(f)
    snap = run_formula_path()
    if formula is None and (refresh_formula or not snap.exists()):
        snap.write_text(json.dumps(f, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Công thức: {f['label']} ({f['formula_id']}@{f['version']}), {src}")
    OUT_SCORES.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.mkdir(exist_ok=True)
    results, val_logs, inv_logs, privacy = {}, {}, {}, {}
    for f in sorted((ROOT / "04-ai-analysis").glob("CAND-*.json")):
        cid = f.stem
        pr = ROOT / "02-anonymized" / f"{cid}.privacy_report.json"
        if not pr.exists():
            problems.append(f"{cid}: không có privacy_report, bỏ qua")
            continue
        privacy[cid] = json.loads(pr.read_text(encoding="utf-8"))
        if privacy[cid]["ai_processing"] != "approved":
            problems.append(f"{cid}: privacy_blocked, bỏ qua")
            continue
        perr = check_profile(cid)
        if perr:
            problems.append(f"{cid}: parsed_profiles: {'; '.join(perr)}")
            continue
        ai_cv = (ROOT / "02-anonymized" / f"{cid}.ai_cv.md").read_text(encoding="utf-8")
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            analysis, log = validate(raw, ai_cv)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            analysis, log = None, [f"V2 schema_failed: {type(e).__name__} {e}"]
        val_logs[cid] = log
        if analysis is None:
            problems.append(f"{cid}: ai_failed: {log[-1]}")
            continue
        prof = PROFILES[cid]
        before, call_rec = None, None
        try:
            before = compute(cid, analysis, prof)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            problems.append(f"{cid}: không tính được điểm: {type(e).__name__} {e}")
            continue
        try:
            merged = merge_call(cid, analysis, prof, log)
            if merged:
                compute(cid, merged[0], merged[1])
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            problems.append(f"{cid}: cuộc gọi không dùng được, chấm theo CV: {e}")
            merged = None
        if merged:
            analysis, prof, call_rec = merged
        score = compute(cid, analysis, prof)
        inv_logs[cid] = check_invariants(score, analysis, prof)
        if call_rec:
            score["before_call"] = {k: before[k] for k in ("overall_score", "score_range", "band", "known_criteria")}
            score["call"] = call_rec
        (OUT_SCORES / f"{cid}.score.json").write_text(json.dumps(score, ensure_ascii=False, indent=2), encoding="utf-8")
        score["_analysis"] = analysis
        results[cid] = score
    if not results:
        return [], problems + ["không có ứng viên nào chấm được"]

    mrank = {"passed": 0, "warning": 1, "failed_penalty": 2, "failed_hard": 3}
    after = FORMULA["needs_review_ranked_after_verified"]
    ranking = sorted(results, key=lambda c: (GROUPS.index(results[c].get("group") or GROUPS[0]), results[c]["mandatory_status"] == "failed_hard",
                                             after and results[c]["needs_review"],
                                             -results[c]["overall_score"], -results[c]["evidence_coverage_pct"],
                                             -results[c]["confidence_score"], mrank[results[c]["mandatory_status"]], c))
    (ROOT / "06-output" / "ranking.json").write_text(json.dumps(
        [{"rank": k, "candidate_id": c, "overall_score": results[c]["overall_score"],
          "score_range": results[c]["score_range"], "band": results[c]["band"],
          "known_criteria": results[c]["known_criteria"],
          "confidence_score": results[c]["confidence_score"], "evidence_coverage_pct": results[c]["evidence_coverage_pct"],
          "mandatory_status": results[c]["mandatory_status"]} for k, c in enumerate(ranking, 1)],
        ensure_ascii=False, indent=2), encoding="utf-8")
    report = build_report(results, ranking, val_logs, inv_logs, privacy)
    (OUT_REPORT / f"{CFG['requisition_id']}_bao-cao-cham-diem.md").write_text(report, encoding="utf-8")

    for k, c in enumerate(ranking, 1):
        r = results[c]
        bad = [n for n, ok in inv_logs[c] if not ok]
        print(f"#{k} {c}: {r['overall_score']} {r['score_range'] or ''} {r['band']} data={r['known_criteria']} conf={r['confidence_score']}({r['confidence_level']}) "
              f"{'group=' + r['group'] + ' ' if r.get('group') else ''}cov={r['evidence_coverage_pct']}% mand={r['mandatory_status']} invariants={'OK' if not bad else bad}")
    return ranking, problems
