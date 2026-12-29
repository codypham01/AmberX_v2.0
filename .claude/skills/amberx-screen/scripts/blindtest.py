"""AmberX blind test (D2): does the ranking agree with recruiters as well as recruiters agree with each other?

  10-blind-test/rank-sheet.csv     candidate ids in a shuffled order, no scores. Each recruiter reads the
                                   masked CVs, fills in `rank` (1 = best, ties allowed) and saves a copy
                                   as ranks-<label>.csv, without seeing AmberX's result or each other's.
  07-report/<REQ>_blind-test.md    the comparison.

Agreement is Spearman's rank correlation: 1 = same order, 0 = unrelated, -1 = reversed.
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import statistics
from pathlib import Path

MIN_CVS, MIN_RATERS, MARGIN = 10, 2, 0.05


def make_sheet(run: Path) -> Path:
    ids = [json.loads(p.read_text(encoding="utf-8")) for p in (run / "02-anonymized").glob("CAND-*.privacy_report.json")]
    ids = [r["candidate_id"] for r in ids if r["ai_processing"] == "approved"]
    ids.sort(key=lambda c: hashlib.sha256(f"{run.name}/{c}".encode()).hexdigest())  # stable, unrelated to score
    p = run / "10-blind-test" / "rank-sheet.csv"
    p.parent.mkdir(exist_ok=True)
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["candidate_id", "rank", "comment"])
        w.writerows([c, "", ""] for c in ids)
    return p


def average_ranks(values: dict) -> dict:
    """{id: value} -> {id: rank}, equal values share the average rank."""
    out, pos = {}, 1
    for _, grp in itertools.groupby(sorted(values, key=values.get), key=values.get):
        grp = list(grp)
        for c in grp:
            out[c] = pos + (len(grp) - 1) / 2
        pos += len(grp)
    return out


def spearman(a: dict, b: dict) -> float | None:
    ids = sorted(set(a) & set(b))
    if len(ids) < 3:
        return None
    ra, rb = average_ranks({c: a[c] for c in ids}), average_ranks({c: b[c] for c in ids})
    x, y = [ra[c] for c in ids], [rb[c] for c in ids]
    if len(set(x)) == 1 or len(set(y)) == 1:
        return None
    return statistics.correlation(x, y)


def read_ranks(path: Path) -> tuple[dict, list[str]]:
    ranks, errs = {}, []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        text = fh.read()
    delim = ";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","  # Excel in a VN locale
    for row in csv.DictReader(text.splitlines(), delimiter=delim):
        cid, val = (row.get("candidate_id") or "").strip(), (row.get("rank") or "").strip().replace(",", ".")
        if not cid:
            continue
        try:
            ranks[cid] = float(val)
        except ValueError:
            errs.append(f"{cid}: chưa có hạng")
    return ranks, errs


def compare(run: Path) -> dict:
    ranking = json.loads((run / "06-output" / "ranking.json").read_text(encoding="utf-8"))
    amber = {r["candidate_id"]: r["rank"] for r in ranking}
    raters, errs = {}, []
    for f in sorted((run / "10-blind-test").glob("ranks-*.csv")):
        ranks, e = read_ranks(f)
        raters[f.stem[6:]] = ranks
        errs += [f"{f.stem[6:]}: {x}" for x in e]
    common = set(amber).intersection(*raters.values()) if raters else set()
    amber = {c: amber[c] for c in common}
    raters = {k: {c: v[c] for c in common} for k, v in raters.items()}
    ah = {k: spearman(amber, v) for k, v in raters.items()}
    hh = {f"{a} - {b}": spearman(raters[a], raters[b]) for a, b in itertools.combinations(raters, 2)}
    ah_v, hh_v = [v for v in ah.values() if v is not None], [v for v in hh.values() if v is not None]
    res = {"n": len(common), "raters": len(raters), "amber_vs": ah, "between": hh, "errors": errs,
           "amber_mean": statistics.mean(ah_v) if ah_v else None, "between_mean": statistics.mean(hh_v) if hh_v else None}
    if len(common) < MIN_CVS or len(raters) < MIN_RATERS or not ah_v or not hh_v:
        res["verdict"] = "insufficient"
    else:
        res["verdict"] = "pass" if res["amber_mean"] >= res["between_mean"] - MARGIN else "fail"
    ar = average_ranks(amber)
    human = {c: statistics.mean(average_ranks(v)[c] for v in raters.values()) for c in common}
    res["gaps"] = sorted(((c, ar[c], round(human[c], 1)) for c in common), key=lambda x: (-abs(x[1] - x[2]), x[0]))[:5]
    calls = [c for c in common if (run / "04-ai-analysis" / "calls" / f"{c}.json").exists()]
    res["with_calls"] = len(calls)
    return res


VERDICT = {
    "insufficient": f"**Chưa đủ dữ liệu để kết luận.** Cần ít nhất {MIN_RATERS} người xếp và {MIN_CVS} CV chung; nên có 3–5 người và 20–30 CV.",
    "pass": "**Đạt.** AmberX đồng ý với recruiter không kém mức các recruiter đồng ý với nhau.",
    "fail": "**Chưa đạt.** AmberX lệch với recruiter nhiều hơn mức các recruiter lệch nhau. Xem các ứng viên lệch nhất rồi chỉnh tiêu chí hoặc công thức; "
            "chưa nên dựa vào thứ hạng.",
}


def write_report(run: Path, req: str) -> tuple[Path, dict]:
    r = compare(run)
    f = lambda v: "không tính được" if v is None else f"{v:.2f}"  # noqa: E731
    L = [f"# Thử mù - {req}", "", VERDICT[r["verdict"]], "",
         f"- Số CV mọi người cùng xếp: {r['n']} · Số người xếp: {r['raters']}",
         f"- AmberX so với recruiter (trung bình): **{f(r['amber_mean'])}**",
         f"- Recruiter so với nhau (trung bình): **{f(r['between_mean'])}**",
         "- Thang đo: 1 = cùng thứ tự, 0 = không liên quan, -1 = ngược hẳn (tương quan hạng Spearman).", ""]
    if r["with_calls"]:
        L += [f"> ⚠️ {r['with_calls']} ứng viên đã có thông tin từ cuộc gọi mà người xếp hạng không thấy, nên phép so sánh chưa công bằng.", ""]
    L += ["| Cặp | Mức đồng ý |", "|---|---:|"]
    L += [f"| AmberX - {k} | {f(v)} |" for k, v in r["amber_vs"].items()] + [f"| {k} | {f(v)} |" for k, v in r["between"].items()]
    L += ["", "## Ứng viên lệch nhiều nhất", "", "| Ứng viên | Hạng AmberX | Hạng recruiter (trung bình) |", "|---|---:|---:|"]
    L += [f"| {c} | {a:g} | {h:g} |" for c, a, h in r["gaps"]]
    if r["errors"]:
        L += ["", "## Thiếu trong phiếu", ""] + [f"- {e}" for e in r["errors"]]
    p = run / "07-report" / f"{req}_blind-test.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p, r
