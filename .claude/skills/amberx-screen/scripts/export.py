"""AmberX export: the engine's results as files people can open and send.

Reads only engine outputs (06-output/, 04-ai-analysis/, 03-config/, privacy reports)
and the decision log. Never reads the identity vault, so every file carries CAND ids,
never names. Writes to 07-report/:

  <REQ>_report.html               always: interactive report, one offline file (see dashboard.py)
  <REQ>_ranking.csv               always (UTF-8 with BOM so Excel shows Vietnamese)
  <REQ>_ranking.xlsx              if openpyxl is installed: ranking, breakdown,
                                  screening questions and decisions, with filters
  <REQ>_report.docx               always: shortlist report for the hiring manager
  <REQ>_report.pdf                if reportlab and a Unicode font are available
  <REQ>_screening-call-sheet.md   questions for the screening call, per candidate (B4)

Questions come straight from the analysis: why_not_items, mandatory rules still
'unknown', and criteria with no evidence. No AI call, no new judgement.
Words come from labels.py, the look of Excel, Word and PDF from office.py.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

import dashboard
import decisions as dec
import office
import labels
from labels import say, tag, tones

L = {
    "vi": {
        "title": "Báo cáo sàng lọc", "rank": "Hạng", "cand": "Ứng viên", "score": "Điểm", "band": "Mức",
        "conf": "Tin cậy", "mand": "Yêu cầu bắt buộc", "decision": "Quyết định", "reason": "Lý do",
        "crit": "Tiêu chí", "weight": "Trọng số", "state": "Kết quả", "contrib": "Đóng góp",
        "strengths": "Điểm mạnh", "whynot": "Cần xác minh / lo ngại", "questions": "Câu hỏi cho cuộc gọi sàng lọc",
        "generated": "Tạo lúc", "excluded": "Không chấm", "blocked": "bị Privacy Gate chặn",
        "none": "(chưa có)", "verify": "Xác minh", "clarify": "Làm rõ", "rule_q": "Xác nhận yêu cầu bắt buộc",
        "crit_q": "Hỏi thêm về", "crit_q_tail": "CV chưa có thông tin", "call_title": "Phiếu câu hỏi sàng lọc",
        "call_note": "Câu hỏi lấy từ phần cần xác minh trong phân tích. Không hỏi về tuổi, giới tính, gia đình, "
                     "sức khoẻ, tôn giáo, dân tộc, quê quán.",
        "decision_note": "Quyết định là của recruiter. Báo cáo chỉ là hỗ trợ.", "stage": "Vòng", "date": "Ngày",
        "range": "Khoảng điểm", "known": "Có dữ liệu", "coverage": "Có bằng chứng trực tiếp (%)", "source": "Nguồn", "raw": "Điểm tiêu chí",
        "assess": "Nhận xét", "quotes": "Trích dẫn", "channel": "Kênh", "region": "Khu vực", "by": "Người ghi", "question": "Câu hỏi",
        "criteria": "Tiêu chí v", "overview": "Xếp hạng", "ask_first": "Hỏi trước", "depth": "Độ mạnh bằng chứng", "why": "Vì sao cần xem xét",
        "sheets": ("Xếp hạng", "Chi tiết tiêu chí", "Câu hỏi khi gọi", "Quyết định"),
    },
    "en": {
        "title": "Screening report", "rank": "Rank", "cand": "Candidate", "score": "Score", "band": "Band",
        "conf": "Confidence", "mand": "Mandatory rules", "decision": "Decision", "reason": "Reason",
        "crit": "Criterion", "weight": "Weight", "state": "Result", "contrib": "Contribution",
        "strengths": "Strengths", "whynot": "To verify / concerns", "questions": "Screening call questions",
        "generated": "Generated", "excluded": "Not scored", "blocked": "blocked by the Privacy Gate",
        "none": "(none)", "verify": "Verify", "clarify": "Clarify", "rule_q": "Confirm mandatory requirement",
        "crit_q": "Ask about", "crit_q_tail": "the CV has no information", "call_title": "Screening call sheet",
        "call_note": "Questions come from the items to verify in the analysis. Never ask about age, gender, family, "
                     "health, religion, ethnicity or place of origin.",
        "decision_note": "The decision is the recruiter's. This report is decision support.", "stage": "Stage",
        "date": "Date", "range": "Score range", "known": "Has data", "coverage": "Direct evidence (%)", "source": "Source", "raw": "Criterion score",
        "assess": "Assessment", "quotes": "Quotes", "channel": "Channel", "region": "Region", "by": "Recorded by", "question": "Question",
        "criteria": "Criteria v", "overview": "Ranking", "ask_first": "Ask first", "depth": "Evidence strength", "why": "Why it needs a review",
        "sheets": ("Ranking", "Criteria", "Call questions", "Decisions"),
    },
}


def _j(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def collect(run: Path) -> dict:
    cfg = _j(run / "03-config" / "requisition.json")
    ranking = _j(run / "06-output" / "ranking.json")
    rank_list = ranking["ranking"] if isinstance(ranking, dict) else ranking
    cands = []
    for r in rank_list:
        cid = r["candidate_id"]
        score = _j(run / "06-output" / "scores" / f"{cid}.score.json")
        ana_p = run / "04-ai-analysis" / f"{cid}.json"
        ana = _j(ana_p) if ana_p.exists() else {}
        cands.append({"rank": r["rank"], "id": cid, "score": score, "analysis": ana})
    blocked = []
    for pr in sorted((run / "02-anonymized").glob("CAND-*.privacy_report.json")):
        rep = _j(pr)
        if rep.get("ai_processing") != "approved":
            blocked.append(rep["candidate_id"])
    return {"cfg": cfg, "cands": cands, "blocked": blocked, "decisions": dec.latest(run),
            "log": dec.read_all(run), "run": run}


def questions_for(c: dict, t: dict, one_line: bool = True) -> list[str]:
    """`one_line`: criteria the CV says nothing about share one question. A sheet with a box per answer wants them apart."""
    qs, seen, gaps = [], set(), []
    done = set((c["score"].get("call") or {}).get("resolved_why_not") or [])  # answered on the screening call
    for i, w in enumerate(c["analysis"].get("why_not_items") or []):
        if i in done:
            continue
        lead = t["verify"] if w.get("type") == "validation_needed" else t["clarify"]
        qs.append(f"{lead}: {w.get('text', '').strip()}")
    for m in c["score"].get("mandatory_findings") or []:
        if m.get("status") == "unknown":
            qs.append(f"{t['rule_q']}: {m.get('description')}")
            seen.add(m.get("description"))
    for b in c["score"].get("breakdown") or []:
        if b.get("match_state") in ("unknown", "missing") and b.get("name") not in seen:
            gaps.append(b.get("name"))
    qs += [f"{t['crit_q']} {x} ({t['crit_q_tail']})." for x in ([", ".join(gaps)] if one_line and gaps else gaps)]
    for x in c["score"].get("logistics") or []:
        if x["match_state"] != "matched":
            qs.insert(0, f"{t['ask_first']}: {x['name']}. {x['assessment']}")
    return list(dict.fromkeys(qs))


# ---------------------------------------------------------------- shared content model

def num(x, lang: str) -> str:
    """99.28 -> 99,3 in Vietnamese, 99.3 in English."""
    s = f"{x:.1f}".removesuffix(".0")
    return s if lang == "en" else s.replace(".", ",")


def span(s: dict, lang: str) -> str:
    r = s.get("score_range")
    return f"{num(r[0], lang)}–{num(r[1], lang)}" if r else "-"


def blocks(data: dict, t: dict, lang: str) -> list[tuple]:
    """[(kind, value)] for Word and PDF."""
    cfg, note = data["cfg"], data["cfg"].get("report_note") or t["decision_note"]
    out = [("h1", cfg.get("job_title") or cfg["requisition_id"]),
           ("small", f"{t['title']} · {cfg['requisition_id']} · {dt.date.today():%d/%m/%Y} · {t['criteria']}{cfg.get('criteria_version', '')}"),
           ("p", note.lstrip("> ").replace("**", "")), ("h2", t["overview"])]
    rows = [[t["rank"], t["cand"], t["score"], t["range"], t["band"], t["known"], t["mand"], t["decision"]]]
    for c in data["cands"]:
        s, d = c["score"], data["decisions"].get(c["id"])
        rows.append([c["rank"], c["id"], num(s["overall_score"], lang), span(s, lang), tag(s, lang), s.get("known_criteria") or "-",
                     say("mandatory", s["mandatory_status"], lang), say("decision", d["decision"], lang) if d else t["none"]])
    out.append(("table", rows))
    if data["blocked"]:
        out.append(("p", f"{t['excluded']}: {', '.join(data['blocked'])} - {t['blocked']}."))
    for c in data["cands"]:
        s, a = c["score"], c["analysis"]
        out.append(("h2", f"{c['rank']}. {c['id']} · {num(s['overall_score'], lang)} · {tag(s, lang)}"))
        out.append(("small", f"{t['conf']}: {say('confidence', s['confidence_level'], lang)} ({s['confidence_score']}) · "
                             f"{t['known']}: {s.get('known_criteria') or '-'}"))
        if s.get("review_reasons"):
            out.append(("p", f"{t['why']}: {'; '.join(s['review_reasons'])}."))
        out.append(("table", [[t["crit"], t["weight"], t["state"], t["raw"], t["contrib"]]]
                    + [[b["name"], f"{num(b['weight_pct'], lang)}%", say("state", b["match_state"], lang), num(b["raw_score"], lang),
                        num(b["weighted_contribution"], lang)] for b in s.get("breakdown") or []]))
        levels = [d for b in s.get("breakdown") or [] for d in b.get("depth") or []]
        if levels:
            out.append(("h3", t["depth"]))
            out += [("bullet", labels.depth(d, lang)) for d in levels]
        if s.get("mandatory_findings"):
            out.append(("h3", t["mand"]))
            out += [("bullet", f"{m['description']}: {say('mandatory', m['outcome'], lang)}") for m in s["mandatory_findings"]]
        if a.get("strengths"):
            out.append(("h3", t["strengths"]))
            out += [("bullet", str(x.get("text", x) if isinstance(x, dict) else x)) for x in a["strengths"]]
        if a.get("why_not_items"):
            out.append(("h3", t["whynot"]))
            out += [("bullet", f"{say('concern', w.get('type'), lang)}: {w.get('text')}") for w in a["why_not_items"]]
        qs = questions_for(c, t)
        if qs:
            out.append(("h3", t["questions"]))
            out += [("bullet", q) for q in qs]
    return out


# ---------------------------------------------------------------- writers

def write_csv(data: dict, path: Path, t: dict, lang: str):
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([t["rank"], t["cand"], t["score"], t["band"], t["conf"], t["mand"], t["decision"], t["stage"], t["reason"]])
        for c in data["cands"]:
            s, d = c["score"], data["decisions"].get(c["id"]) or {}
            w.writerow([office.safe_cell(x) for x in (
                c["rank"], c["id"], s["overall_score"], tag(s, lang), s["confidence_score"], say("mandatory", s["mandatory_status"], lang),
                say("decision", d.get("decision"), lang), say("stage", d.get("stage"), lang), d.get("reason", ""))])


def write_xlsx(data: dict, path: Path, t: dict, lang: str) -> bool:
    wb = office.workbook()
    if wb is None:
        return False
    names, tone = t["sheets"], tones(lang)
    crits = [b["name"] for b in (data["cands"][0]["score"].get("breakdown") or [])] if data["cands"] else []
    rows = [[t["rank"], t["cand"], t["score"], t["range"], t["band"], t["conf"], t["known"], t["mand"], t["decision"], t["stage"], t["reason"],
             t["coverage"], *crits]]
    for c in data["cands"]:
        s, d = c["score"], data["decisions"].get(c["id"]) or {}
        by = {b["name"]: b["raw_score"] for b in s.get("breakdown") or []}
        rows.append([c["rank"], c["id"], s["overall_score"], span(s, lang), tag(s, lang), s["confidence_score"],
                     s.get("known_criteria"), say("mandatory", s["mandatory_status"], lang), say("decision", d.get("decision"), lang),
                     say("stage", d.get("stage"), lang), d.get("reason", ""), s.get("evidence_coverage_pct"), *(by.get(n) for n in crits)])
    office.add_sheet(wb, names[0], rows, [7, 15, 11, 13, 17, 9, 11, 16, 16, 13, 36, 14] + [13] * len(crits), tones=tone, bars=(t["score"], *crits))

    rows = [[t["cand"], t["crit"], t["weight"], t["state"], t["source"], t["raw"], t["contrib"], t["assess"], t["quotes"]]]
    for c in data["cands"]:
        for b in c["score"].get("breakdown") or []:
            rows.append([c["id"], b["name"], b["weight_pct"], say("state", b["match_state"], lang), say("source", b["provenance"], lang), b["raw_score"],
                         b["weighted_contribution"], "\n".join([b.get("assessment", ""), *(labels.depth(d, lang) for d in b.get("depth") or [])]), " | ".join(e.get("quote", "") for e in b.get("evidence") or [])])
    office.add_sheet(wb, names[1], rows, [12, 24, 10, 15, 17, 11, 11, 48, 52], tones=tone, bars=(t["raw"],))

    rows = [[t["cand"], "#", t["question"]]] + [[c["id"], i, q] for c in data["cands"] for i, q in enumerate(questions_for(c, t), 1)]
    office.add_sheet(wb, names[2], rows, [12, 6, 100])

    rows = [[t["date"], t["cand"], t["stage"], t["decision"], t["reason"], t["channel"], t["region"], t["score"], t["by"]]]
    rows += [[r.get("occurred_on") or r["ts"][:10], r["candidate_id"], say("stage", r["stage"], lang), say("decision", r["decision"], lang), r["reason"],
              say("channel", r.get("source"), lang), (r.get("region") or {}).get("city"), r.get("score_at_decision"), r.get("decided_by")]
             for r in data["log"]]
    office.add_sheet(wb, names[3], rows, [12, 12, 14, 17, 52, 15, 16, 9, 14], tones=tone)
    wb.save(path)
    return True


def write_call_sheet(data: dict, path: Path, t: dict, lang: str):
    lines = [f"# {t['call_title']} - {data['cfg']['requisition_id']}", "", t["call_note"], ""]
    for c in data["cands"]:
        s = c["score"]
        lines += [f"## {c['rank']}. {c['id']} · {num(s['overall_score'], lang)} · {tag(s, lang)}", ""]
        qs = questions_for(c, t)
        lines += [f"{i}. {q}" for i, q in enumerate(qs, 1)] or [t["none"]]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def run(run_dir: Path, lang: str = "vi") -> dict:
    lang = lang if lang in L else "vi"
    t = L[lang]
    data = collect(run_dir)
    req = data["cfg"]["requisition_id"]
    out_dir = run_dir / "07-report"
    out_dir.mkdir(parents=True, exist_ok=True)
    made, skipped = [f"{req}_report.html"], {}
    dashboard.write(data, out_dir / f"{req}_report.html", lang, questions_for, t)
    if write_xlsx(data, out_dir / f"{req}_ranking.xlsx", t, lang):
        made.append(f"{req}_ranking.xlsx")
    else:
        skipped["xlsx"] = "openpyxl not installed (CSV written instead)"
    content, footer, tone = blocks(data, t, lang), f"AmberX · {req} · {t['decision_note']}", tones(lang)
    office.write_docx(content, out_dir / f"{req}_report.docx", footer, tone)
    made.append(f"{req}_report.docx")
    why = office.write_pdf(content, out_dir / f"{req}_report.pdf", footer, tone)
    if why:
        skipped["pdf"] = why
    else:
        made.append(f"{req}_report.pdf")
    write_call_sheet(data, out_dir / f"{req}_screening-call-sheet.md", t, lang)
    write_csv(data, out_dir / f"{req}_ranking.csv", t, lang)
    return {"dir": out_dir, "made": made + [f"{req}_screening-call-sheet.md", f"{req}_ranking.csv"], "skipped": skipped}
