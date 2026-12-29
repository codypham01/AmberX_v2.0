"""AmberX export: the engine's results as files people can open and send.

Reads only engine outputs (06-output/, 04-ai-analysis/, 03-config/, privacy reports)
and the decision log. Never reads the identity vault, so every file carries CAND ids,
never names. Writes to 07-report/:

  <REQ>_report.html               always: interactive report, one offline file (see dashboard.py)
  <REQ>_ranking.csv               always (UTF-8 with BOM so Excel shows Vietnamese)
  <REQ>_ranking.xlsx              if openpyxl is installed: ranking, breakdown,
                                  screening questions and decisions, with filters
  <REQ>_report.docx               always (stdlib writer): shortlist report for the hiring manager
  <REQ>_report.pdf                if reportlab and a Unicode font are available
  <REQ>_screening-call-sheet.md   questions for the screening call, per candidate (B4)

Questions come straight from the analysis: why_not_items, mandatory rules still
'unknown', and criteria with no evidence. No AI call, no new judgement.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import dashboard
import decisions as dec

L = {
    "vi": {
        "title": "Báo cáo sàng lọc", "rank": "Hạng", "cand": "Ứng viên", "score": "Điểm", "band": "Band",
        "conf": "Tin cậy", "mand": "Luật bắt buộc", "decision": "Quyết định", "reason": "Lý do",
        "crit": "Tiêu chí", "weight": "Trọng số", "state": "Kết quả", "contrib": "Đóng góp",
        "strengths": "Điểm mạnh", "whynot": "Cần xác minh / lo ngại", "questions": "Câu hỏi cho cuộc gọi sàng lọc",
        "generated": "Tạo lúc", "excluded": "Không chấm", "blocked": "bị Privacy Gate chặn",
        "none": "(chưa có)", "verify": "Xác minh", "clarify": "Làm rõ", "rule_q": "Xác nhận yêu cầu bắt buộc",
        "crit_q": "Hỏi thêm về", "crit_q_tail": "CV chưa có thông tin", "call_title": "Phiếu câu hỏi sàng lọc",
        "call_note": "Câu hỏi lấy từ phần cần xác minh trong phân tích. Không hỏi về tuổi, giới tính, gia đình, "
                     "sức khoẻ, tôn giáo, dân tộc, quê quán.",
        "decision_note": "Quyết định là của recruiter. Báo cáo chỉ là hỗ trợ.", "stage": "Vòng", "date": "Ngày",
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
        "date": "Date",
    },
}
FONT_CANDIDATES = [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf",
                   "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]


def safe_cell(v):
    """Spreadsheet formula injection guard: AI text never starts a cell with = + - @."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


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


def questions_for(c: dict, t: dict) -> list[str]:
    qs, seen = [], set()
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
            qs.append(f"{t['crit_q']} {b.get('name')} ({t['crit_q_tail']}).")
    return list(dict.fromkeys(qs))


# ---------------------------------------------------------------- shared content model

def blocks(data: dict, t: dict) -> list[tuple]:
    cfg = data["cfg"]
    out = [("h1", f"{t['title']} - {cfg['requisition_id']} - {cfg.get('job_title', '')}"),
           ("p", f"{t['generated']}: {dt.date.today().isoformat()} · engine {cfg.get('engine_version', '')} · "
                 f"criteria v{cfg.get('criteria_version', '')}"),
           ("p", cfg.get("report_note") or t["decision_note"])]
    rows = [[t["rank"], t["cand"], t["score"], t["band"], t["conf"], t["mand"], t["decision"]]]
    for c in data["cands"]:
        s, d = c["score"], data["decisions"].get(c["id"])
        rows.append([str(c["rank"]), c["id"], f"{s['overall_score']:g}", s["band"], str(s["confidence_score"]),
                     s["mandatory_status"], f"{d['decision']} ({d['stage']})" if d else t["none"]])
    out.append(("table", rows))
    if data["blocked"]:
        out.append(("p", f"{t['excluded']}: {', '.join(data['blocked'])} - {t['blocked']}."))
    for c in data["cands"]:
        s, a = c["score"], c["analysis"]
        out.append(("h2", f"#{c['rank']} {c['id']} - {s['overall_score']:g} ({s['band']}, {t['conf']} {s['confidence_score']})"))
        br = [[t["crit"], t["weight"], t["state"], t["contrib"]]]
        for b in s.get("breakdown") or []:
            br.append([b["name"], f"{b['weight_pct']}%", b["match_state"], f"{b['weighted_contribution']:g}"])
        out.append(("table", br))
        for m in s.get("mandatory_findings") or []:
            out.append(("bullet", f"{t['mand']}: {m['description']} - {m['outcome']}"))
        if a.get("strengths"):
            out.append(("h3", t["strengths"]))
            out += [("bullet", str(x.get("text", x) if isinstance(x, dict) else x)) for x in a["strengths"]]
        if a.get("why_not_items"):
            out.append(("h3", t["whynot"]))
            out += [("bullet", f"[{w.get('type')}] {w.get('text')}") for w in a["why_not_items"]]
        qs = questions_for(c, t)
        if qs:
            out.append(("h3", t["questions"]))
            out += [("bullet", q) for q in qs]
    return out


# ---------------------------------------------------------------- writers

def write_csv(data: dict, path: Path, t: dict):
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([t["rank"], t["cand"], t["score"], t["band"], t["conf"], t["mand"], t["decision"], t["stage"], t["reason"]])
        for c in data["cands"]:
            s, d = c["score"], data["decisions"].get(c["id"]) or {}
            w.writerow([safe_cell(x) for x in (c["rank"], c["id"], s["overall_score"], s["band"], s["confidence_score"],
                                                 s["mandatory_status"], d.get("decision", ""), d.get("stage", ""),
                                                 d.get("reason", ""))])


def write_xlsx(data: dict, path: Path, t: dict) -> bool:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        from openpyxl.utils import get_column_letter
    except ImportError:
        return False
    wb = Workbook()

    def sheet(ws, header, rows, widths):
        ws.append(header)
        for r in rows:
            ws.append([safe_cell(x) for x in r])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, wdt in enumerate(widths):
            ws.column_dimensions[get_column_letter(i + 1)].width = wdt
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")

    crits = [b["name"] for b in (data["cands"][0]["score"].get("breakdown") or [])] if data["cands"] else []
    ws = wb.active
    ws.title = "Ranking"
    rows = []
    for c in data["cands"]:
        s, d = c["score"], data["decisions"].get(c["id"]) or {}
        by = {b["name"]: b["weighted_contribution"] for b in s.get("breakdown") or []}
        rows.append([c["rank"], c["id"], s["overall_score"], s["band"], s["confidence_score"], s["mandatory_status"],
                     s.get("evidence_coverage_pct"), d.get("decision", ""), d.get("stage", ""), d.get("reason", "")]
                    + [by.get(n) for n in crits])
    sheet(ws, [t["rank"], t["cand"], t["score"], t["band"], t["conf"], t["mand"], "Evidence %", t["decision"],
               t["stage"], t["reason"]] + crits, rows, [7, 11, 8, 11, 9, 13, 10, 12, 13, 40] + [12] * len(crits))

    ws = wb.create_sheet("Breakdown")
    rows = []
    for c in data["cands"]:
        for b in c["score"].get("breakdown") or []:
            quotes = " | ".join(e.get("quote", "") for e in b.get("evidence") or [])
            rows.append([c["id"], b["name"], b["weight_pct"], b["match_state"], b["provenance"], b["raw_score"],
                         b["weighted_contribution"], b.get("assessment", ""), quotes])
    sheet(ws, [t["cand"], t["crit"], t["weight"], t["state"], "Provenance", "Raw", t["contrib"], "Assessment",
               "Evidence"], rows, [11, 24, 9, 16, 14, 8, 11, 50, 50])

    ws = wb.create_sheet("Screening questions")
    rows = [[c["id"], i, q] for c in data["cands"] for i, q in enumerate(questions_for(c, t), 1)]
    sheet(ws, [t["cand"], "#", t["questions"]], rows, [11, 5, 90])

    ws = wb.create_sheet("Decisions")
    rows = [[r["ts"], r["candidate_id"], r["stage"], r["decision"], r["reason"], r.get("source"),
             (r.get("region") or {}).get("city"), r.get("score_at_decision"), r.get("decided_by")] for r in data["log"]]
    sheet(ws, [t["date"], t["cand"], t["stage"], t["decision"], t["reason"], "Source", "Region", t["score"], "By"],
          rows, [24, 11, 13, 12, 50, 12, 14, 8, 12])
    wb.save(path)
    return True


def write_docx(content: list[tuple], path: Path):
    """Minimal valid .docx with the standard library: headings, paragraphs, bullets, tables."""
    def run(text, bold=False, size=None):
        props = ("<w:b/>" if bold else "") + (f'<w:sz w:val="{size}"/>' if size else "")
        return (f"<w:r>{'<w:rPr>' + props + '</w:rPr>' if props else ''}"
                f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r>')

    body = []
    for kind, val in content:
        if kind in ("h1", "h2", "h3"):
            size = {"h1": 32, "h2": 26, "h3": 22}[kind]
            body.append(f'<w:p><w:pPr><w:spacing w:before="200" w:after="80"/></w:pPr>{run(val, True, size)}</w:p>')
        elif kind == "p":
            body.append(f"<w:p>{run(val)}</w:p>")
        elif kind == "bullet":
            body.append(f'<w:p><w:pPr><w:ind w:left="360" w:hanging="240"/></w:pPr>{run("• " + val)}</w:p>')
        elif kind == "table":
            trs = []
            for i, row in enumerate(val):
                tcs = "".join(f"<w:tc><w:tcPr><w:tcW w:w=\"0\" w:type=\"auto\"/></w:tcPr><w:p>{run(str(c), i == 0)}</w:p></w:tc>"
                              for c in row)
                trs.append(f"<w:tr>{tcs}</w:tr>")
            borders = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
                              for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{borders}</w:tblBorders>'
                        f"</w:tblPr>{''.join(trs)}</w:tbl><w:p/>")
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body) +
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" '
           'w:left="1134" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" '
              'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)


def find_font() -> str | None:
    return next((f for f in FONT_CANDIDATES if Path(f).exists()), None)


def write_pdf(content: list[tuple], path: Path) -> str | None:
    """Returns None on success, else why it was skipped."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        return "reportlab not installed"
    font = find_font()
    if not font:
        return "no Unicode TTF font found for Vietnamese text"
    pdfmetrics.registerFont(TTFont("AmberX", font))
    st = {k: ParagraphStyle(k, fontName="AmberX", fontSize=sz, leading=sz * 1.3, spaceBefore=sb, spaceAfter=3,
                            leftIndent=li)
          for k, sz, sb, li in (("h1", 15, 4, 0), ("h2", 12, 10, 0), ("h3", 10.5, 6, 0), ("p", 9, 2, 0),
                                ("bullet", 9, 0, 10), ("cell", 8, 0, 0))}
    flow = []
    for kind, val in content:
        if kind == "table":
            tbl = Table([[Paragraph(escape(str(c)), st["cell"]) for c in row] for row in val], repeatRows=1)
            tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                     ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
                                     ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            flow += [tbl, Spacer(1, 6)]
        else:
            flow.append(Paragraph(escape(("• " if kind == "bullet" else "") + val), st[kind]))
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40).build(flow)
    return None


def write_call_sheet(data: dict, path: Path, t: dict):
    lines = [f"# {t['call_title']} - {data['cfg']['requisition_id']}", "", t["call_note"], ""]
    for c in data["cands"]:
        s = c["score"]
        lines.append(f"## {c['id']} (#{c['rank']}, {s['overall_score']:g}, {s['band']})")
        qs = questions_for(c, t)
        lines += [f"{i}. {q}" for i, q in enumerate(qs, 1)] or [t["none"]]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def run(run_dir: Path, lang: str = "vi") -> dict:
    t = L.get(lang, L["vi"])
    data = collect(run_dir)
    req = data["cfg"]["requisition_id"]
    out_dir = run_dir / "07-report"
    out_dir.mkdir(parents=True, exist_ok=True)
    made, skipped = [], {}
    write_csv(data, out_dir / f"{req}_ranking.csv", t)
    made.append(f"{req}_ranking.csv")
    if write_xlsx(data, out_dir / f"{req}_ranking.xlsx", t):
        made.append(f"{req}_ranking.xlsx")
    else:
        skipped["xlsx"] = "openpyxl not installed (CSV written instead)"
    content = blocks(data, t)
    write_docx(content, out_dir / f"{req}_report.docx")
    made.append(f"{req}_report.docx")
    why = write_pdf(content, out_dir / f"{req}_report.pdf")
    if why:
        skipped["pdf"] = why
    else:
        made.append(f"{req}_report.pdf")
    write_call_sheet(data, out_dir / f"{req}_screening-call-sheet.md", t)
    made.append(f"{req}_screening-call-sheet.md")
    dashboard.write(data, out_dir / f"{req}_report.html", lang, questions_for)
    made.insert(0, f"{req}_report.html")
    return {"dir": out_dir, "made": made, "skipped": skipped}
