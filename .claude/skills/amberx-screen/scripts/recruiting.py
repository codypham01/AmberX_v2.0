"""AmberX recruiting report: funnel, time, cost and channels, for one requisition or all of them. No AI, no names.

Inputs: the decision log, received dates from the vault (dates only), 03-config/hiring-plan.json, and two
files the user fills through commands: 06-output/costs.jsonl (append-only) and 06-output/sources.json.

Definitions (spec 08; SHRM/ANSI for cost per hire):
  time to fill   requisition opened -> offer accepted
  time to hire   CV received -> offer accepted
  cost per hire  (internal + external recruiting cost) / accepted offers
Every rate names its denominator, every duration shows median, p90 and n, and small samples are marked.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

import dashboard
import decisions as dec
import funnel
import office
import plan
from labels import say

EXTERNAL = {"job_ad": "Phí đăng tin", "agency": "Dịch vụ săn người", "referral_bonus": "Thưởng giới thiệu", "event": "Sự kiện, hội chợ",
            "tool": "Công cụ, phần mềm", "background_check": "Kiểm tra lý lịch", "travel": "Đi lại", "other": "Khác"}
INTERNAL = {"recruiter_time": "Thời gian recruiter", "interviewer_time": "Thời gian người phỏng vấn", "training": "Đào tạo tuyển dụng",
            "admin": "Hành chính"}
CATEGORIES = {**EXTERNAL, **INTERNAL}
SMALL, SMALL_MARK, LATE_MARK = funnel.SMALL, " ⚠️ mẫu nhỏ", " ⚠️ quá hạn"
FUNNEL, KEY, KIND = "Phễu", "Chỉ số chính", "Báo cáo tuyển dụng"
GONE = ("reject", "declined", "withdrawn")
SPANS = (("Nhận CV → shortlist", "received", "shortlisted"), ("Shortlist → phỏng vấn", "shortlisted", "interviewed"),
         ("Phỏng vấn → offer", "interviewed", "offered"), ("Offer → ứng viên nhận", "offered", "accepted"),
         ("Time to hire: nhận CV → nhận offer", "received", "accepted"), ("Nhận offer → đi làm", "accepted", "hired"))


# ---------------------------------------------------------------- what the user records
def costs_path(run: Path) -> Path:
    return run / "06-output" / "costs.jsonl"


def costs(run: Path) -> list[dict]:
    """Entries still in force: a void line cancels the one it names, and both stay in the file."""
    p = costs_path(run)
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    gone = {r["void"] for r in rows if "void" in r}
    return [r for r in rows if "void" not in r and r["id"] not in gone]


def _append(run: Path, rec: dict):
    p = costs_path(run)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def add_cost(run: Path, category: str, amount: float | None = None, hours: float | None = None, rate: float | None = None,
             channel: str | None = None, on: str | None = None, note: str = "") -> dict:
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of {list(CATEGORIES)}")
    if channel and channel not in dec.SOURCES:
        raise ValueError(f"channel must be one of {dec.SOURCES}")
    if (amount is None) == (hours is None):
        raise ValueError("give --amount, or --hours with --rate")
    if hours is not None:
        if not rate:
            raise ValueError("--hours needs --rate (cost of one hour in VND)")
        amount = hours * rate
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("the amount must be more than 0; use --void to cancel an entry")
    day = plan.date(on, "--on") if on else dt.date.today()
    if day > dt.date.today():
        raise ValueError("the date is in the future")
    if note and (errs := [e for e in dec.reason_problems(note + "     ", run) if "required" not in e]):
        raise ValueError("; ".join(errs).replace("reason", "note"))
    p = costs_path(run)
    n = sum(1 for x in p.read_text(encoding="utf-8").splitlines() if x.strip()) if p.exists() else 0
    rec = {"id": n + 1, "date": day.isoformat(), "category": category, "amount": round(amount), "channel": channel,
           "hours": hours, "note": note.strip() or None}
    _append(run, rec)
    return rec


def void_cost(run: Path, cost_id: int):
    if cost_id not in {r["id"] for r in costs(run)}:
        raise ValueError(f"no cost entry {cost_id} in force")
    p = costs_path(run)
    n = sum(1 for x in p.read_text(encoding="utf-8").splitlines() if x.strip())
    _append(run, {"id": n + 1, "void": cost_id})


def set_source(run: Path, source: str, cids: list[str]) -> int:
    if source not in dec.SOURCES:
        raise ValueError(f"source must be one of {dec.SOURCES}")
    vault = funnel.vault(run)
    bad = [c for c in cids if c not in vault]
    if bad or not cids:
        raise ValueError(f"not a candidate of this run: {', '.join(bad)}" if bad else "name the candidates")
    p = run / "06-output" / "sources.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    d.update({c: source for c in cids})
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    return len(cids)


# ---------------------------------------------------------------- figures
def dates(recs: list[dict], received: str | None) -> dict[str, dt.date]:
    """First date of each step that was really recorded. A step nobody recorded stays out: no guess."""
    out = {"received": dt.date.fromisoformat(received)} if received else {}
    for r in recs:
        day = dt.date.fromisoformat(r.get("occurred_on") or r["ts"][:10])
        step = ("hired" if r["decision"] == "hired" else "accepted" if r["decision"] == "accepted" else "offered" if r["decision"] == "offer"
                else "interviewed" if r["stage"] in ("interview", "final") and r["decision"] != "shortlist"
                else "shortlisted" if r["decision"] in ("shortlist", "advance") else None)
        if step:
            out[step] = min(day, out.get(step, day))
    return out


def spread(days: list[int]) -> dict:
    s = sorted(days)
    return {"n": len(s), "median": median(s) if s else None, "p90": s[math.ceil(0.9 * len(s)) - 1] if s else None}


def collect(runs: list[Path], today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    chan = defaultdict(lambda: {"cvs": 0, "shortlisted": 0, "offered": 0, "accepted": 0, "cost": 0})
    spans, month = defaultdict(list), defaultdict(lambda: defaultdict(int))
    by_cat, rows, fill = defaultdict(int), [], []
    scores = {"all": [], "shortlisted": []}
    failed = answered = took = hires = bad_dates = 0
    for run in runs:
        v, log, src = funnel.vault(run), funnel.log(run), funnel.sources(run)
        rp = run / "06-output" / "ranking.json"
        scored = {r["candidate_id"]: r for r in json.loads(rp.read_text(encoding="utf-8"))} if rp.exists() else {}
        pl, cost, taken = plan.load(run), costs(run), []
        n_level = defaultdict(int)
        for cid in set(v) | set(scored):
            recs = log.get(cid, [])
            lv = funnel.level(recs, cid in scored)
            for i in range(lv + 1):
                n_level[funnel.STEPS[i]] += 1
            c = chan[src.get(cid) or "unknown"]
            c["cvs"] += 1
            for step in ("shortlisted", "offered", "accepted"):
                c[step] += lv >= funnel.STEPS.index(step)
            offered = lv >= funnel.STEPS.index("offered")
            answered += offered and any(r["decision"] in ("accepted", "declined", "hired", "withdrawn", "reject") for r in recs)
            took += lv >= funnel.STEPS.index("accepted")
            d = dates(recs, (v.get(cid) or {}).get("received_at"))
            for step, day in d.items():
                month[f"{day:%Y-%m}"][step] += 1
            for name, a, b in SPANS:
                if a in d and b in d:
                    if d[b] >= d[a]:
                        spans[name].append((d[b] - d[a]).days)
                    else:
                        bad_dates += 1
            # Someone who accepted and then pulled out did not fill the job; a start date alone means they accepted.
            if recs and recs[-1]["decision"] not in GONE and ("accepted" in d or "hired" in d):
                taken.append(d.get("accepted") or d["hired"])
            s = scored.get(cid)
            if s and isinstance(s.get("overall_score"), (int, float)):
                scores["all"].append(s["overall_score"])
                if lv >= funnel.STEPS.index("shortlisted"):
                    scores["shortlisted"].append(s["overall_score"])
                failed += s.get("mandatory_status") not in ("passed", None)
        for x in cost:
            by_cat[x["category"]] += x["amount"]
            if x.get("channel"):
                chan[x["channel"]]["cost"] += x["amount"]
        hires += len(taken)
        need, opened = pl.get("headcount") or 1, pl.get("opened_at")
        done = len(taken) >= need
        days = None
        if opened:
            end = sorted(taken)[need - 1] if done else today
            days = (end - dt.date.fromisoformat(opened)).days
            if done and days >= 0:
                fill.append(days)
            elif done:
                bad_dates += 1
        rows.append({"req": run.name, "steps": [n_level[s] for s in funnel.STEPS], "taken": len(taken), "need": need, "filled": done, "days": days,
                     "late": bool(not done and pl.get("target_date") and pl["target_date"] < today.isoformat()),
                     "cost": sum(x["amount"] for x in cost)})
    ext, inn = sum(by_cat[c] for c in EXTERNAL), sum(by_cat[c] for c in INTERNAL)
    steps = [(s, sum(r["steps"][i] for r in rows)) for i, s in enumerate(funnel.STEPS)]
    return {"reqs": rows, "steps": steps, "channels": {k: dict(x) for k, x in chan.items()},
            "fill": spread(fill), "spans": [(name, spread(spans[name])) for name, _, _ in SPANS],
            "months": {m: dict(x) for m, x in sorted(month.items())}, "categories": {c: by_cat[c] for c in CATEGORIES if by_cat[c]},
            "external": ext, "internal": inn, "hires": hires, "cph": (ext + inn) / hires if hires else None,
            "answered": answered, "took": took, "bad_dates": bad_dates,
            "avg": {k: sum(x) / len(x) if x else None for k, x in scores.items()}, "failed": (failed, len(scores["all"]))}


# ---------------------------------------------------------------- report
def share(a: int, b: int, what: str) -> str:
    return "-" if not b else f"{100 * a / b:.0f}% ({a}/{b} {what}){SMALL_MARK if b < SMALL else ''}"


def _num(x) -> str:
    return "-" if x is None else f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def tables(d: dict) -> list[tuple[str, list[list], str]]:
    """[(heading, rows with a header row, note)]: the one source for Markdown, HTML and Excel."""
    n = dict(d["steps"])
    out = []
    rows, prev = [["Bước", "Số ứng viên", "So với bước trước"]], None
    for s, k in d["steps"]:
        rows.append([funnel.VI[s], k, "" if prev is None else share(k, prev, "ở bước trước")])
        prev = k
    out.append((FUNNEL, rows, "Tính theo bước xa nhất mỗi ứng viên đã tới, nên người đã có offer được tính là đã qua các bước trước đó."))
    money = lambda x: "-" if x is None else plan.VND(round(x))  # noqa: E731
    total = d["external"] + d["internal"]
    late = sum(r["late"] for r in d["reqs"])
    out.append((KEY, [
        ["Chỉ số", "Kết quả"],
        ["Tổng chi phí tuyển", money(total) if total else "chưa ghi chi phí"],
        ["Chi phí mỗi người nhận offer (cost per hire)", (str(money(d["cph"])) + (SMALL_MARK if d["hires"] < SMALL else "")) if total and d["hires"] else "-"],
        ["Tỷ lệ nhận offer", share(d["took"], d["answered"], "offer đã có trả lời")],
        ["Offer chưa có trả lời", n["offered"] - d["answered"]],
        ["Vị trí đã đủ người", f"{sum(r['filled'] for r in d['reqs'])}/{len(d['reqs'])}"],
        ["Vị trí quá hạn tuyển", late],
        ["Điểm trung bình: tất cả / vào shortlist", f"{_num(d['avg']['all'])} / {_num(d['avg']['shortlisted'])}"],
        ["Không đạt hoặc chưa rõ yêu cầu bắt buộc", share(d["failed"][0], d["failed"][1], "đã chấm")]],
        "Cost per hire = (chi phí nội bộ + bên ngoài) / số người nhận offer. Người đã nhận rồi rút lui không được tính. Chỉ đúng khi đã ghi đủ chi phí."))
    rows = [["Khoảng thời gian (ngày)", "Trung vị", "90% trong vòng", "Số mẫu"]]
    spans = [("Time to fill: mở vị trí → đủ người", d["fill"]), *d["spans"]]
    empty = [name for name, s in spans if not s["n"]]
    for name, s in [x for x in spans if x[1]["n"]]:
        rows.append([name, _num(s["median"]), _num(s["p90"]), f"{s['n']}{SMALL_MARK if 0 < s['n'] < SMALL else ''}"])
    if len(rows) == 1:
        rows.append(["Chưa có bước nào đủ ngày để tính", "-", "-", 0])
    out.append(("Thời gian", rows, "Chỉ tính bước có ghi ngày. Ngày nhận CV là ngày đưa CV vào AmberX."
                + (f" Chưa có dữ liệu: {'; '.join(empty)}." if empty and len(empty) < len(spans) else "")
                + (f" Bỏ qua {d['bad_dates']} khoảng có ngày ngược." if d["bad_dates"] else "")))
    rows = [["Kênh", "CV", "Shortlist", "Offer", "Nhận offer", "CV vào shortlist", "Chi phí", "Chi phí mỗi CV shortlist", "Chi phí mỗi người nhận offer"]]
    for k, c in sorted(d["channels"].items(), key=lambda x: (x[0] == "unknown", -x[1]["shortlisted"], -x[1]["cvs"])):
        per = lambda b: money(c["cost"] / b) if c["cost"] and b else "-"  # noqa: E731
        rows.append([say("channel", k), c["cvs"], c["shortlisted"], c["offered"], c["accepted"], share(c["shortlisted"], c["cvs"], "CV"),
                     money(c["cost"]) if c["cost"] else "-", per(c["shortlisted"]), per(c["accepted"])])
    out.append(("Kênh tuyển", rows, "Chi phí theo kênh chỉ gồm khoản có ghi kênh."))
    if d["categories"]:
        rows = [["Khoản", "Loại", "Số tiền", "Tỷ trọng"]]
        rows += [[CATEGORIES[c], "Bên ngoài" if c in EXTERNAL else "Nội bộ", money(a), f"{100 * a / total:.0f}%"]
                 for c, a in sorted(d["categories"].items(), key=lambda x: -x[1])]
        out.append(("Chi phí", rows, ""))
    rows = [["Vị trí", "CV", "Shortlist", "Offer", "Nhận offer / cần tuyển", "Tình trạng", "Chi phí"]]
    for r in d["reqs"]:
        st = dict(zip(funnel.STEPS, r["steps"]))
        when = "chưa ghi ngày mở" if r["days"] is None else f"{r['days']} ngày"
        rows.append([r["req"], st["received"], st["shortlisted"], st["offered"], f"{r['taken']}/{r['need']}",
                     f"Đủ người, {when}" if r["filled"] else f"Đang mở, {when}{LATE_MARK if r['late'] else ''}",
                     money(r["cost"]) if r["cost"] else "-"])
    out.append(("Từng vị trí", rows, ""))
    if d["months"]:
        rows = [["Tháng", *(funnel.VI[s] for s in funnel.STEPS if s != "screened")]]
        rows += [[m, *(x.get(s, 0) for s in funnel.STEPS if s != "screened")] for m, x in d["months"].items()]
        out.append(("Theo tháng", rows, "Số việc xảy ra trong tháng, theo ngày được ghi."))
    return out


def markdown(tabs, title: str, kind: str = KIND) -> str:
    L = [f"# {kind} - {title}", ""]
    for head, rows, note in tabs:
        L += [f"## {head}", "", "| " + " | ".join(map(str, rows[0])) + " |", "|" + "---|" * len(rows[0])]
        L += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows[1:]] + [""]
        L += [note, ""] if note else []
    return "\n".join(L)


CSS = """main{max-width:1120px;margin:auto}section{padding:18px 20px;margin:16px 0}section h2{margin-bottom:10px}section>p{margin:10px 0 0}
th{font-weight:600;font-size:13px;color:var(--mute)}td{font-variant-numeric:tabular-nums}.n{text-align:right;white-space:nowrap}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px 28px;margin:0}
.tiles dt{color:var(--mute);font-size:13px}.tiles dd{margin:2px 0 0;font-size:22px;font-weight:650;line-height:1.3}.tiles small{display:block;font-size:13px;font-weight:400;color:var(--mute)}
.t{width:42%;vertical-align:middle}.t i{display:block;height:12px;border-radius:4px;background:var(--mark)}
@media(max-width:600px){.t{width:26%}th,td{padding-right:12px}}@media print{section{break-inside:avoid}}"""


def _cell(v) -> str:
    """Escaped text; a warning mark becomes a chip."""
    s = html.escape(str(v))
    for mark in (SMALL_MARK, LATE_MARK):
        s = s.replace(mark, f' <span class="chip warn">{mark.removeprefix(" ⚠️ ")}</span>')
    return s


def _table(rows: list[list], bars: list[int] | None = None) -> str:
    """Numbers and amounts line up on the right. `bars`: one length per row, drawn after the first column."""
    right = office.numeric(rows)
    cls = lambda i: ' class="n"' if right[i] else ""  # noqa: E731
    top = max(bars or [1]) or 1
    out = "<thead><tr>" + "".join(('<th scope="col"></th>' if bars and i == 1 else "") + f'<th scope="col"{cls(i)}>{html.escape(str(c))}</th>'
                                  for i, c in enumerate(rows[0])) + "</tr></thead><tbody>"
    for k, r in enumerate(rows[1:]):
        bar = f'<td class="t" aria-hidden="true"><i style="width:{100 * bars[k] / top:.1f}%"></i></td>' if bars else ""
        out += "<tr>" + "".join((bar if i == 1 else "") + f"<td{cls(i)}>{_cell(c)}</td>" for i, c in enumerate(r)) + "</tr>"
    return f'<div class="scroll"><table>{out}</tbody></table></div>'


def _tiles(rows: list[list]) -> str:
    """Name / value rows as figures: "50% (1/2 offer)" shows 50% large and the rest under it."""
    out = ""
    for name, value in rows[1:]:
        big, _, rest = str(value).partition(" (")
        if not rest and SMALL_MARK in big:
            big, rest = big.replace(SMALL_MARK, ""), SMALL_MARK
        out += f"<div><dt>{html.escape(name)}</dt><dd>{html.escape(big)}" + (f"<small>{_cell(rest.replace(')', '', 1))}</small>" if rest else "") + "</dd></div>"
    return f'<dl class="tiles">{out}</dl>'


def page(tabs, title: str, today: dt.date, bars: list[int] | None = None, kind: str = KIND) -> str:
    body = ""
    for head, rows, note in tabs:
        inner = (_table(rows, bars) if head == FUNNEL else _tiles(rows) if head == KEY else _table(rows))
        body += f'<section class="card"><h2>{html.escape(head)}</h2>{inner}' + (f'<p class="mute small">{html.escape(note)}</p>' if note else "") + "</section>"
    return (f'<!DOCTYPE html>\n<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">"
            f"<title>{kind} - {html.escape(title)}</title><style>{dashboard.theme()}{CSS}</style></head>"
            f'<body><main class="wrap"><p class="brand">AmberX</p><h1>{kind}</h1>'
            f'<p class="mute small">{html.escape(title)} · {today:%d/%m/%Y} · không có tên ứng viên</p>{body}</main></body></html>\n')


def excel(tabs, path: Path) -> bool:
    wb = office.workbook()
    if wb is None:
        return False
    for head, rows, note in tabs:
        office.add_sheet(wb, head, rows, note=note)
    wb.save(path)
    return True


def write(runs: list[Path], base: Path, stem: str, title: str, today: dt.date | None = None) -> tuple[str, list[str]]:
    d = collect(runs, today)
    tabs = tables(d)
    return markdown(tabs, title), publish(tabs, base, stem, KIND, title, [k for _, k in d["steps"]], today)


def publish(tabs, base: Path, stem: str, kind: str, title: str, bars: list[int] | None = None, today: dt.date | None = None) -> list[str]:
    """The same tables as Markdown, HTML and Excel. Returns the file names."""
    base.mkdir(parents=True, exist_ok=True)
    (base / f"{stem}.md").write_text(markdown(tabs, title, kind), encoding="utf-8")
    (base / f"{stem}.html").write_text(page(tabs, title, today or dt.date.today(), bars, kind), encoding="utf-8")
    made = [f"{stem}.html", f"{stem}.md"]
    if excel(tabs, base / f"{stem}.xlsx"):
        made.append(f"{stem}.xlsx")
    return made
