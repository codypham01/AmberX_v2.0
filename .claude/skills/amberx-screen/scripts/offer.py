"""AmberX offer: terms the user sets, checked against the band and Vietnamese labour rules, approved, then drafted.

  08-hiring/offer/CAND-NNN.json   the terms. No name. The user gives every figure; AmberX never proposes one.
  08-hiring/offer/log.jsonl       every approved version, append-only: the negotiation history
  07-report/CAND-NNN_offer.md     the check: band, legal limits, estimated take-home, employer cost

An approval belongs to the exact terms approved: change one figure and it no longer counts.
Take-home is an ESTIMATE from references/vn-payroll.json (resident, insurance paid on the full gross).
Dependants are family information, so they are never asked for: the report shows 0, 1 and 2 side by side.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import decisions
import plan

LAW = Path(__file__).resolve().parent.parent / "references" / "vn-payroll.json"
LEVELS = {"manager": "Người quản lý doanh nghiệp", "college": "Cần trình độ cao đẳng trở lên",
          "vocational": "Cần trung cấp, công nhân kỹ thuật, nhân viên nghiệp vụ", "other": "Công việc khác"}
KEYS = {"candidate_id", "salary", "level", "probation_days", "probation_pay_pct", "contract_months", "start_date", "valid_until",
        "region", "work_location", "allowances", "bonus", "benefits", "band_exception", "approval"}
STALE_DAYS = 180


def path(run: Path, cid: str) -> Path:
    return run / "08-hiring" / "offer" / f"{cid}.json"


def law() -> dict:
    return json.loads(LAW.read_text(encoding="utf-8"))


def at(rows: list[dict], day: dt.date) -> dict:
    """The entry in force on that day; before the first one, the first."""
    return next((r for r in reversed(rows) if r["from"] <= day.isoformat()), rows[0])


def template(cid: str) -> dict:
    return {"candidate_id": cid, "salary": {"amount": None, "basis": "gross"}, "level": "", "probation_days": None,
            "probation_pay_pct": 100, "contract_months": None, "start_date": "", "valid_until": "", "region": "I",
            "work_location": "", "allowances": [], "bonus": "", "benefits": [], "band_exception": "",
            "approval": {"approved_by": None, "approved_at": None, "terms_hash": None}}


# ---------------------------------------------------------------- money
def insurance(gross: float, day: dt.date, region: str, who: str, p: dict) -> float:
    ins = p["insurance"]
    cap = ins["cap_multiple"] * at(p["insurance_reference_level"], day)["amount"]
    ucap = ins["cap_multiple"] * at(p["min_wage_monthly"], day)[region]
    r = ins[f"{who}_pct"]
    return (min(gross, cap) * (r["social"] + r["health"]) + min(gross, ucap) * r["unemployment"]) / 100


def tax(taxable: float, p: dict) -> float:
    total, low = 0.0, 0
    for top, pct in p["income_tax"]["monthly_brackets"]:
        if taxable <= low:
            break
        total += (min(taxable, top or taxable) - low) * pct / 100
        low = top
    return total


def net(gross: float, day: dt.date, region: str, dependants: int, p: dict) -> float:
    after = gross - insurance(gross, day, region, "employee", p)
    t = p["income_tax"]
    return after - tax(max(0.0, after - t["personal_deduction"] - dependants * t["dependant_deduction"]), p)


def gross_for(target: float, day: dt.date, region: str, dependants: int, p: dict) -> float:
    lo, hi = target, target * 2
    for _ in range(60):  # net grows with gross, so halving always closes in
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if net(mid, day, region, dependants, p) < target else (lo, mid)
    return hi


# ---------------------------------------------------------------- terms
def terms_hash(t: dict) -> str:
    body = {k: v for k, v in t.items() if k != "approval"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def approved(t: dict) -> bool:
    a = t.get("approval") or {}
    return bool(a.get("approved_at")) and a.get("terms_hash") == terms_hash(t)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, (list, dict)):
        for x in (v.values() if isinstance(v, dict) else v):
            yield from _strings(x)


def check(run: Path, t: dict, today: dt.date | None = None) -> list[tuple[str, str]]:
    """[(block | warn, message in Vietnamese)]"""
    out, block, warn = [], lambda m: out.append(("block", m)), lambda m: out.append(("warn", m))
    today, p = today or dt.date.today(), law()
    if set(t) - KEYS:
        block(f"trường lạ: {sorted(set(t) - KEYS)}")
    sal = t.get("salary") or {}
    amount, basis = sal.get("amount"), sal.get("basis")
    if not _num(amount) or amount < 1_000_000:
        block("chưa có mức lương tháng (ghi đủ số đồng, ví dụ 45000000)")
        amount = None
    if basis not in plan.BASES:
        block("lương phải ghi rõ gross hoặc net")
    if t.get("region") not in ("I", "II", "III", "IV"):
        block("vùng lương tối thiểu phải là I, II, III hoặc IV")
    if t.get("level") not in LEVELS:
        block(f"level phải là một trong {list(LEVELS)} (quyết định thời gian thử việc tối đa)")
    start = until = None
    for key, what in (("start_date", "ngày bắt đầu"), ("valid_until", "hạn trả lời")):
        try:
            d = plan.date(t.get(key) or "")
            start, until = (d, until) if key == "start_date" else (start, d)
        except ValueError:
            block(f"{what} chưa có hoặc sai dạng (2027-01-15)")
    if start and start < today:
        block("ngày bắt đầu đã qua")
    if until and until < today:
        block("hạn trả lời đã qua")
    if start and until and until > start:
        block("hạn trả lời sau ngày bắt đầu")
    if start and start.weekday() >= 5:
        warn("ngày bắt đầu rơi vào cuối tuần")
    if until and 0 <= (until - today).days < 3:
        warn("ứng viên có chưa tới 3 ngày để trả lời")

    months, days, pay = t.get("contract_months"), t.get("probation_days"), t.get("probation_pay_pct")
    pr = p["probation"]
    if months is not None and (not _num(months) or not 0 < months <= 36):
        block("thời hạn hợp đồng: để trống nếu không xác định thời hạn, hoặc ghi 1-36 tháng")
    if not _num(days) or days < 0:
        block("chưa có số ngày thử việc (0 nếu không thử việc)")
    elif days:
        limit = pr["max_days"].get(t.get("level"))
        if limit and days > limit:
            block(f"thử việc {days} ngày vượt mức tối đa {limit} ngày{' làm việc' if t['level'] == 'other' else ''} "
                  f"cho loại công việc này ({pr['source']})")
        if _num(months) and months < 1:
            block("hợp đồng dưới 1 tháng không được thử việc")
        if t.get("level") == "manager":
            warn("mức 180 ngày chỉ áp dụng cho người quản lý doanh nghiệp theo Luật Doanh nghiệp, không phải mọi trưởng nhóm")
        if not _num(pay) or not pr["min_pay_pct"] <= pay <= 100:
            block(f"lương thử việc phải từ {pr['min_pay_pct']}% đến 100% lương chính thức ({pr['source']})")
    for a in t.get("allowances") or []:
        if not (isinstance(a, dict) and str(a.get("name") or "").strip() and _num(a.get("amount")) and a["amount"] >= 0):
            block("mỗi phụ cấp cần name và amount")
            break

    if amount and start and t.get("region") in ("I", "II", "III", "IV") and basis in plan.BASES:
        floor = at(p["min_wage_monthly"], start)
        gross = amount if basis == "gross" else gross_for(amount, start, t["region"], 0, p)
        if gross < floor[t["region"]]:
            block(f"lương thấp hơn lương tối thiểu vùng {t['region']}: {plan.money(floor[t['region']])} ({floor['source']})")
        if start.isoformat() > p["known_until"]:
            warn(f"số liệu lương tối thiểu chỉ chắc tới {day_vi(p['known_until'])}: kiểm tra lại quy định mới")
    if (today - plan.date(p["verified_on"])).days > STALE_DAYS:
        warn(f"số liệu thuế, bảo hiểm kiểm tra lần cuối {day_vi(p['verified_on'])}: cập nhật references/vn-payroll.json")
    band = plan.load(run).get("salary_band")
    if not band:
        warn("chưa có khung lương được duyệt (`plan --salary-min --salary-max`)")
    elif amount and basis in plan.BASES:
        if band["basis"] != basis:
            warn(f"khung lương tính theo {band['basis']}, offer theo {basis}: chưa so sánh được")
        elif amount > band["max"]:
            if str(t.get("band_exception") or "").strip():
                warn(f"vượt khung {plan.money(amount - band['max'])}. Lý do ngoại lệ: {t['band_exception'].strip()}")
            else:
                block(f"vượt khung tối đa {plan.money(band['max'])}: cần lý do ở band_exception")
        elif amount < band["min"]:
            warn(f"thấp hơn khung tối thiểu {plan.money(band['min'])}")
    for s in _strings({k: v for k, v in t.items() if k not in ("approval", "candidate_id")}):
        if s.strip() and any("email" in e or "real name" in e for e in decisions.reason_problems(s + "     ", run)):
            block("điều khoản có tên thật hoặc thông tin liên hệ: bỏ ra, thư sẽ tự điền tên")
            break
    return out


def terms_lines(t: dict, lang: str = "vi") -> list[str]:
    """The agreed terms as plain lines, for the letter."""
    en, s = lang == "en", t["salary"]
    m = (lambda n: f"VND {n:,.0f}") if en else plan.money
    d = lambda x: f"{plan.date(x):%d/%m/%Y}"  # noqa: E731
    L = [f"{'Salary' if en else 'Mức lương'}: {m(s['amount'])}{' per month' if en else '/tháng'} ({s['basis']})"]
    for a in t.get("allowances") or []:
        L.append(f"{a['name']}: {m(a['amount'])}{' per month' if en else '/tháng'}")
    L.append(f"{'Start date' if en else 'Ngày bắt đầu dự kiến'}: {d(t['start_date'])}")
    if t.get("probation_days"):
        unit = ("working days" if en else "ngày làm việc") if t["level"] == "other" else ("days" if en else "ngày")
        L.append(f"Probation: {t['probation_days']} {unit}, {t['probation_pay_pct']}% pay" if en
                 else f"Thời gian thử việc: {t['probation_days']} {unit}, hưởng {t['probation_pay_pct']}% lương")
    n = t.get("contract_months")
    L.append((f"Contract: {n} months" if n else "Contract: indefinite term") if en
             else (f"Hợp đồng: {n} tháng" if n else "Hợp đồng: không xác định thời hạn"))
    for key, vi, e in (("work_location", "Nơi làm việc", "Place of work"), ("bonus", "Thưởng", "Bonus")):
        if str(t.get(key) or "").strip():
            L.append(f"{e if en else vi}: {t[key].strip()}")
    if t.get("benefits"):
        L.append(f"{'Benefits' if en else 'Phúc lợi'}: " + "; ".join(t["benefits"]))
    return L


def history(run: Path, cid: str) -> list[dict]:
    p = run / "08-hiring" / "offer" / "log.jsonl"
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    return [r for r in rows if r["candidate_id"] == cid]


def day_vi(iso: str) -> str:
    return f"{plan.date(iso):%d/%m/%Y}"


def report(run: Path, t: dict, found: list) -> str:
    cid, p = t["candidate_id"], law()
    L = [f"# Kiểm tra offer - {cid}", "",
         "Đã duyệt." if approved(t) else "**Chưa duyệt.** Người có quyền phải duyệt đúng bản này trước khi soạn thư.", ""]
    L += [f"- {'**CHẶN**' if lv == 'block' else 'CẢNH BÁO'}: {m}" for lv, m in found] or ["- Không có vấn đề nào."]
    sp = run / "06-output" / "scores" / f"{cid}.score.json"
    call = (json.loads(sp.read_text(encoding="utf-8")).get("call") or {}) if sp.exists() else {}
    want = (call.get("logistics") or {}).get("expected_salary")
    L += ["", f"Lương ứng viên mong muốn (lời khi gọi): {want or 'chưa có'}"]
    band = plan.load(run).get("salary_band")
    if band:
        L.append(f"Khung được duyệt: {plan.money_range(band['min'], band['max'])} ({band['basis']})")
    if not any(lv == "block" for lv, _ in found):
        L += ["", "## Điều khoản", ""] + [f"- {x}" for x in terms_lines(t)]
        s, day, reg = t["salary"], plan.date(t["start_date"]), t["region"]
        L += ["", "## Ước tính mỗi tháng", "",
              "| Người phụ thuộc | Gross | Bảo hiểm NLĐ đóng | Thuế TNCN | Thực nhận |", "|---:|---:|---:|---:|---:|"]
        for n in (0, 1, 2):
            g = s["amount"] if s["basis"] == "gross" else gross_for(s["amount"], day, reg, n, p)
            i, take = insurance(g, day, reg, "employee", p), net(g, day, reg, n, p)
            L.append(f"| {n} | {plan.money(g)} | {plan.money(i)} | {plan.money(g - i - take)} | {plan.money(take)} |")
        g = s["amount"] if s["basis"] == "gross" else gross_for(s["amount"], day, reg, 0, p)
        L += ["", f"Chi phí công ty ước tính: {plan.money(g + insurance(g, day, reg, 'employer', p))}/tháng "
                  "(lương và bảo hiểm phần công ty; chưa gồm phụ cấp, thưởng, kinh phí công đoàn).",
              "", f"Ước tính cho người cư trú, đóng bảo hiểm trên toàn bộ lương, chưa tính phụ cấp. Số liệu kiểm tra ngày {day_vi(p['verified_on'])}. "
                  "Không phải bảng lương hay tư vấn thuế; kế toán xác nhận trước khi cam kết số thực nhận.",
              "Nếu ký hợp đồng thử việc riêng dưới 3 tháng, thuế có thể bị khấu trừ 10% mỗi lần trả thay vì theo bảng trên."]
    rounds = history(run, cid)
    if rounds:
        L += ["", "## Các bản đã duyệt", "", "| Lần | Ngày | Lương | Bắt đầu |", "|---:|---|---:|---|"]
        L += [f"| {i} | {day_vi(r['ts'][:10])} | {plan.money(r['terms']['salary']['amount'])} ({r['terms']['salary']['basis']}) | "
              f"{day_vi(r['terms']['start_date'])} |" for i, r in enumerate(rounds, 1)]
    return "\n".join(L) + "\n"


def run(run_dir: Path, cid: str, approve_by: str | None = None, today: dt.date | None = None) -> tuple[list, bool, bool]:
    """(findings, approved, created)."""
    if not (run_dir / "02-anonymized" / f"{cid}.privacy_report.json").exists():
        raise ValueError(f"{cid} is not a candidate of this run")
    if (decisions.latest(run_dir).get(cid) or {}).get("decision") in ("reject", "withdrawn", "declined"):
        raise ValueError(f"{cid}: the recorded decision rules out an offer")
    p = path(run_dir, cid)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(template(cid), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return [], False, True
    t = json.loads(p.read_text(encoding="utf-8"))
    if t.get("candidate_id") != cid:
        raise ValueError("candidate_id does not match the file name")
    found = check(run_dir, t, today)
    if approve_by and any(lv == "block" for lv, _ in found):
        raise ValueError("not approved, fix first: " + "; ".join(m for lv, m in found if lv == "block"))
    if approve_by and not approved(t):
        now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        t["approval"] = {"approved_by": approve_by, "approved_at": now, "terms_hash": terms_hash(t)}
        p.write_text(json.dumps(t, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with (p.parent / "log.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now, "candidate_id": cid, "approved_by": approve_by,
                                 "terms": {k: v for k, v in t.items() if k != "approval"}}, ensure_ascii=False) + "\n")
    out = run_dir / "07-report" / f"{cid}_offer.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report(run_dir, t, found), encoding="utf-8")
    return found, approved(t), False


def ready(run_dir: Path, cid: str, today: dt.date | None = None) -> dict:
    """The approved terms, or ValueError. Checked again: a deadline may have passed since the approval."""
    p = path(run_dir, cid)
    if not p.exists():
        raise ValueError(f"{cid}: no offer terms yet; run `offer` first")
    t = json.loads(p.read_text(encoding="utf-8"))
    bad = [m for lv, m in check(run_dir, t, today) if lv == "block"]
    if bad:
        raise ValueError(f"{cid}: the offer terms do not pass: " + "; ".join(bad))
    if not approved(t):
        raise ValueError(f"{cid}: these exact terms are not approved; the user approves them, then `offer … --approve`")
    return t
