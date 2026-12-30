"""AmberX learning with a person in charge: where the scores and the recruiter disagree, and what one small change to the
formula would do about it. No AI, no names, and nothing is applied: the user reads the proposal and decides.

Who counts, per requisition:
  chosen        shortlisted or further, unless the hire later did not pass probation
  turned down   rejected for something a CV can show (experience, skills, ...), or a hire who did not pass probation
  left out      salary, timing, a closed position, an interview impression, or no reason code: these say nothing about the score
Agreement = share of (chosen, turned down) pairs in the same requisition where the chosen one scores higher. 50% is chance.

A proposal needs enough decisions, several requisitions of one kind and a usable blind test (NEED), and it must also help
requisitions that were not used to pick it (leave one out). Weights are never proposed: they belong to each requisition.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

import blindtest
import decisions as dec
import formula as fm
import recruiting as rec
from files import read_json
import score
from labels import say

# Starting values, not yet checked on real data.
NEED = {"decisions": 30, "runs": 3, "per_side": 2, "blind": 1}
MIN_GAIN = 0.02      # agreement gained on requisitions that did not help pick the change
MAX_WORSE = 0.25     # share of requisitions a change may make worse
MOVES_SHOWN = 15     # rows of the before / after ranking, the biggest moves first
MIN_HELPED = 0.5     # share it must make better, so one lucky requisition is not enough
# One step each. Only numbers of the formula: locked rules, criteria and weights are out of reach.
STEPS = [{"unknown.neutral_value": 10}, {"matched.base": 5, "matched.max_bonus": -5}, {"matched.full_bonus_at_excess_ratio": 0.5},
         {"partial.min": 10}, {"partial.max": 10}, {"evidence.mentioned": 5}, {"evidence.dated": 5}, {"evidence.owned": 5}]
NAMES = {"unknown.neutral_value": "Điểm khi CV không nhắc tới tiêu chí", "matched.base": "Điểm khi vừa đạt ngưỡng kinh nghiệm",
         "matched.max_bonus": "Điểm cộng tối đa khi vượt ngưỡng", "matched.full_bonus_at_excess_ratio": "Vượt bao nhiêu lần thì đủ điểm cộng",
         "partial.min": "Điểm thấp nhất khi đạt một phần", "partial.max": "Điểm cao nhất khi đạt một phần",
         "evidence.mentioned": "Điểm khi chỉ nhắc tên", "evidence.dated": "Điểm khi có dự án và thời gian", "evidence.owned": "Điểm khi nêu rõ phần phụ trách"}
SMALL_PAIRS = 20


# ---------------------------------------------------------------- what people decided
def side(recs: list[dict], outcome: dict | None) -> str | None:
    """"chosen", "turned_down" or None (says nothing about the score)."""
    if outcome and outcome["result"] == "not_passed":
        return "turned_down"
    if recs and recs[-1]["decision"] == "reject" and any(dec.REASONS[c][2] for c in recs[-1].get("reason_codes") or []):
        return "turned_down"
    if any(r["decision"] in ("shortlist", "advance", "offer", "accepted", "hired", "declined") for r in recs):
        return "chosen"
    return None


def read(run: Path) -> dict | None:
    """One scored requisition with its decisions, or None when there is nothing to compare."""
    rp, cp = run / "06-output" / "ranking.json", run / "03-config" / "requisition.json"
    log = defaultdict(list)
    for r in dec.read_all(run):
        log[r["candidate_id"]].append(r)
    if not rp.exists() or not cp.exists() or not log:
        return None
    cfg, outs = read_json(cp), dec.outcomes(run)
    scores = {}
    for r in json.loads(rp.read_text(encoding="utf-8")):
        p = run / "06-output" / "scores" / f"{r['candidate_id']}.score.json"
        if p.exists():
            scores[r["candidate_id"]] = json.loads(p.read_text(encoding="utf-8"))
    sides = {c: side(log.get(c, []), outs.get(c)) for c in scores}
    rejected = [log[c][-1] for c in scores if log.get(c) and log[c][-1]["decision"] == "reject"]
    return {"run": run, "name": run.name, "family": (cfg.get("scoring_template") or cfg.get("job_title") or "").strip(),
            "kinds": {c["criterion_id"]: (c["name"], c["metric_type"]) for c in cfg["criteria"]},
            "scores": scores, "log": log, "outcomes": outs,
            "chosen": sorted(c for c, s in sides.items() if s == "chosen"), "down": sorted(c for c, s in sides.items() if s == "turned_down"),
            "reasons": Counter(k for r in rejected for k in r.get("reason_codes") or []),
            "uncoded": sum(not r.get("reason_codes") for r in rejected),
            "seen": sum(any(r.get("score_at_decision") is not None for r in log[c]) for c, s in sides.items() if s and log.get(c))}


# ---------------------------------------------------------------- agreement
def pairs(points: dict, chosen, down) -> list[float]:
    """1 when the chosen one is higher, 0.5 for a tie, 0 when lower; candidates without a value are skipped."""
    return [1.0 if points[a] > points[b] else 0.5 if points[a] == points[b] else 0.0
            for a in chosen for b in down if points.get(a) is not None and points.get(b) is not None]


def totals(scores: dict) -> dict:
    return {c: s["overall_score"] for c, s in scores.items()}


def usable(r: dict) -> bool:
    return min(len(r["chosen"]), len(r["down"])) >= NEED["per_side"]


def surprises(r: dict) -> list[tuple]:
    """(candidate, score, "high" or "low"): turned down at or above the typical chosen score, or chosen at or below the typical turned-down one."""
    t = totals(r["scores"])
    if not r["chosen"] or not r["down"]:
        return []
    up, low = median(t[c] for c in r["chosen"]), median(t[c] for c in r["down"])
    return [(c, t[c], "high") for c in r["down"] if t[c] >= up] + [(c, t[c], "low") for c in r["chosen"] if t[c] <= low]


def by_criterion(rows: list[dict]) -> list[tuple[str, list[float]]]:
    got = defaultdict(list)
    for r in rows:
        for crit, (name, _) in r["kinds"].items():
            raw = {c: next((b["raw_score"] for b in s["breakdown"] if b["criterion_id"] == crit and b["match_state"] != "unknown"), None)
                   for c, s in r["scores"].items()}
            got[name] += pairs(raw, r["chosen"], r["down"])
    return sorted(((k, v) for k, v in got.items() if v), key=lambda x: mean(x[1]))


# ---------------------------------------------------------------- one change at a time
def variants(f: dict) -> list[tuple[dict, dict]]:
    """[({key: (old, new)}, formula)]: every single step up or down that leaves a valid formula."""
    out = []
    for step in STEPS:
        for sign in (1, -1):
            g, change = copy.deepcopy(f), {}
            for key, d in step.items():
                block, leaf = key.split(".")
                if leaf not in (g.get(block) or {}):
                    break
                old = g[block][leaf]
                g[block][leaf] = round(old + sign * d, 2)
                change[key] = (old, g[block][leaf])
            else:
                if not fm.validate(g):
                    out.append((change, g))
    return out


def rescore(run: Path, f: dict) -> dict:
    """{candidate: total} with another formula, on a copy. The run itself is not touched."""
    with score.scored_copy(run, f) as (_, ranking, _problems, scores):
        return {c: scores[c]["overall_score"] for c in ranking}


def pick(base: list[float], tried: list[list[float]]) -> dict | None:
    """The change that also helps requisitions it was not picked on. base[r], tried[v][r] = agreement in requisition r."""
    n = range(len(base))
    gain = [[t[r] - base[r] for r in n] for t in tried]
    if not gain or len(base) < 2:
        return None
    gain.append([0.0] * len(base))  # keeping the formula is always an option
    keep = len(gain) - 1
    choose = lambda rs: max(range(len(gain)), key=lambda v: (round(mean(gain[v][r] for r in rs), 9), v == keep))  # noqa: E731
    best = choose(n)
    chosen = [choose([r for r in n if r != out]) for out in n]  # picked without `out`
    held_out = mean(gain[chosen[r]][r] for r in n)
    worse = sum(g < 0 for g in gain[best]) / len(base)
    helped = sum(g > 0 for g in gain[best]) / len(base)
    ok = best != keep and helped >= MIN_HELPED and mean(gain[best]) >= MIN_GAIN and held_out >= MIN_GAIN and worse <= MAX_WORSE and sum(c == best for c in chosen) * 2 > len(base)
    return {"best": best, "gain": mean(gain[best]), "held_out": held_out, "worse": worse, "ok": ok}


def readiness(rows: list[dict]) -> list[tuple[str, int, int]]:
    good = [r for r in rows if usable(r)]
    blind = 0
    for r in rows:
        if list((r["run"] / "10-blind-test").glob("ranks-*.csv")):
            blind += blindtest.compare(r["run"])["verdict"] != "insufficient"
    return [("Quyết định nói lên năng lực", sum(len(r["chosen"]) + len(r["down"]) for r in good), NEED["decisions"]),
            (f"Vị trí cùng loại có ít nhất {NEED['per_side']} người được chọn và {NEED['per_side']} người bị loại", len(good), NEED["runs"]),
            ("Vị trí đã thử mù đủ người và đủ CV", blind, NEED["blind"])]


def propose(rows: list[dict], f: dict) -> dict:
    """{"state": "wait" | "none" | "found", ...}"""
    ready = readiness(rows)
    if any(have < need for _, have, need in ready):
        return {"state": "wait", "ready": ready}
    data = []
    for r in filter(usable, rows):
        now = rescore(r["run"], f)
        if pairs(now, r["chosen"], r["down"]):
            data.append((r, now))
    if len(data) < NEED["runs"]:
        return {"state": "none", "ready": ready, "why": "Quá ít vị trí chấm lại được bằng công thức đang dùng."}
    agree = lambda pts, r: mean(pairs(pts, r["chosen"], r["down"]) or [0.5])  # noqa: E731
    options = variants(f)
    print(f"Trying {len(options)} small changes on {len(data)} requisitions, about {len(options) * len(data) // 2 + 1} seconds...", file=sys.stderr)
    points = [[rescore(r["run"], g) for r, _ in data] for _, g in options]
    base = [agree(now, r) for r, now in data]
    res = pick(base, [[agree(p, r) for p, (r, _) in zip(pts, data)] for pts in points])
    if not res or not res["ok"]:
        return {"state": "none", "ready": ready, "why": "Không thay đổi nhỏ nào giúp ích đều trên các vị trí để riêng ra kiểm tra. Nên giữ công thức hiện tại."}
    change, g = options[res["best"]]
    place = lambda pts: {c: k for k, c in enumerate(sorted(pts, key=lambda c: (-pts[c], c)), 1)}  # noqa: E731
    moves = []
    for (r, now), new in zip(data, points[res["best"]]):
        a, b = place(now), place(new)
        moves += [(r["name"], c, now[c], new[c], a[c], b[c]) for c in sorted(now, key=a.get) if c in b and a[c] != b[c]]
    fid = f["formula_id"] if f["formula_id"] not in fm.BUILTIN else f["formula_id"] + "-tuned"
    g.update(formula_id=fid, version=1, label=f"{f['label'].split(' + ')[0]} + chỉnh theo quyết định", based_on=fm.ref_of(f))
    g.pop("created_at", None)
    return {"state": "found", "ready": ready, "change": change, "formula": g, "before": mean(base), "after": mean(base) + res["gain"],
            "held_out": res["held_out"], "worse": res["worse"], "moves": moves, "runs": len(data)}


# ---------------------------------------------------------------- report
def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def tables(rows: list[dict], prop: dict, f: dict) -> list[tuple[str, list[list], str]]:
    n, both = rec._num, [r for r in rows if r["chosen"] and r["down"]]
    allp = [p for r in both for p in pairs(totals(r["scores"]), r["chosen"], r["down"])]
    seen, used = sum(r["seen"] for r in rows), sum(len(r["chosen"]) + len(r["down"]) for r in rows)
    few = rec.SMALL_MARK if len(allp) < SMALL_PAIRS else ""
    out = [(rec.KEY, [["Chỉ số", "Kết quả"],
                      ["AmberX xếp giống recruiter", f"{pct(mean(allp))} ({len(allp)} cặp được chọn / bị loại){few}" if allp else "-"],
                      ["Được chọn / bị loại vì năng lực", f"{sum(len(r['chosen']) for r in rows)} / {sum(len(r['down']) for r in rows)}"],
                      ["Từ chối chưa ghi nhóm lý do", sum(r["uncoded"] for r in rows)],
                      ["Quyết định khi đã có điểm", f"{seen}/{used}"]],
            "100% là luôn xếp người được chọn cao hơn người bị loại, 50% là như tung đồng xu. Nếu recruiter đã xem điểm trước khi quyết định, "
            "con số này cao hơn thực tế; thử mù và kết quả sau tuyển đáng tin hơn.")]
    odd = [["Vị trí", "Ứng viên", "Điểm", "Chỗ lệch", "Lý do đã ghi"]]
    for r in rows:
        for c, s, kind in surprises(r):
            last = (r["log"].get(c) or [{}])[-1]
            failed = (r["outcomes"].get(c) or {}).get("result") == "not_passed"
            why = "Không qua thử việc" if failed else ", ".join(say("reason", k) for k in last.get("reason_codes") or []) or last.get("reason") or "-"
            odd.append([r["name"], c, n(s), "Điểm cao nhưng bị loại" if kind == "high" else "Điểm thấp nhưng được chọn", why])
    out.append(("Chỗ lệch nên xem lại", odd if len(odd) > 1 else [odd[0], ["Chưa có", "-", "-", "-", "-"]],
                "Lệch không có nghĩa là AmberX sai: có thể CV thiếu thông tin, tiêu chí chưa đúng, hoặc quyết định cần xem lại."))
    crit = by_criterion(rows)
    if crit:
        out.append(("Tiêu chí khớp với quyết định", [["Tiêu chí", "Khớp", "Số cặp"]] +
                    [[k, pct(mean(v)), f"{len(v)}{rec.SMALL_MARK if len(v) < SMALL_PAIRS else ''}"] for k, v in crit],
                    "Xếp từ khớp ít nhất. Gần 50% là tiêu chí không giúp phân biệt; dưới 50% là ngược với quyết định. Dùng để xem lại trọng số khi duyệt tiêu chí. "
                    "Cẩn thận với học vấn và địa điểm: chúng có thể gián tiếp phản ánh hoàn cảnh của ứng viên."))
    why = sum((r["reasons"] for r in rows), Counter())
    if why:
        out.append(("Lý do từ chối", [["Lý do", "Số lần", "Dùng để học"]] + [[say("reason", k), v, "Có" if dec.REASONS[k][2] else "Không"] for k, v in why.most_common()], ""))
    outs = [(o, r["scores"].get(c)) for r in rows for c, o in r["outcomes"].items()]
    if outs:
        t = [["Kết quả", "Số người", "Điểm AmberX trung bình", "Quản lý đánh giá (1-4)"]]
        for k in dec.RESULTS:
            got = [(o, s) for o, s in outs if o["result"] == k]
            if got:
                pts, rate = [s["overall_score"] for _, s in got if s], [o["rating"] for o, _ in got if o.get("rating")]
                t.append([say("result", k), f"{len(got)}{rec.SMALL_MARK if len(got) < rec.SMALL else ''}", n(mean(pts)) if pts else "-", n(mean(rate)) if rate else "-"])
        out.append(("Kết quả sau tuyển", t, "Chỉ có ở người đã được tuyển, nên không nói được gì về người đã bị loại."))
    out.append(("Đủ dữ liệu để đề xuất chưa", [["Điều kiện", "Hiện có", "Cần", "Đạt"]] +
                [[a, have, need, "Đạt" if have >= need else "Chưa"] for a, have, need in prop["ready"]],
                "Các mốc này là giá trị khởi điểm, chưa được kiểm chứng."))
    if prop["state"] == "found":
        t = [["Tham số", "Đang dùng", "Đề xuất"]] + [[NAMES[k], n(a), n(b)] for k, (a, b) in prop["change"].items()]
        out.append(("Đề xuất (chưa áp dụng)", t,
                    f"Trên {prop['runs']} vị trí, mức khớp trung bình từ {pct(prop['before'])} lên {pct(prop['after'])}. Trên vị trí để riêng ra kiểm tra, "
                    f"tăng {100 * prop['held_out']:.0f} điểm phần trăm; {pct(prop['worse'])} số vị trí bị kém đi. Công thức dùng chung cho mọi vị trí, "
                    "không riêng loại này. Bạn đồng ý thì mới lưu; lúc nào cũng quay lại công thức cũ được."))
        if prop["moves"]:
            moves = sorted(prop["moves"], key=lambda m: -abs(m[4] - m[5]))
            more = f" Còn {len(moves) - MOVES_SHOWN} người thay đổi ít hơn, không liệt kê." if len(moves) > MOVES_SHOWN else ""
            out.append(("Thứ hạng thay đổi nếu áp dụng", [["Vị trí", "Ứng viên", "Điểm", "Điểm mới", "Hạng", "Hạng mới"]] +
                        [[a, c, n(x), n(y), k, m] for a, c, x, y, k, m in moves[:MOVES_SHOWN]],
                        "Người thay đổi nhiều nhất ở trên. Xếp theo điểm, chưa tính các luật xếp hạng khác." + more))
    else:
        out.append(("Đề xuất", [["Kết luận"], [prop.get("why") or "Chưa đề xuất gì vì chưa đủ dữ liệu. Công thức giữ nguyên."]], f"Công thức đang dùng: {f['label']} ({fm.ref_of(f)})."))
    return out


def run(runs: list[Path], base: Path, f: dict, one_family: bool = False) -> list[dict]:
    """A report per kind of position (or one for exactly the requisitions named), in <base>/learning/."""
    fam = defaultdict(list)
    for r in filter(None, map(read, runs)):
        fam["Các vị trí đã chọn" if one_family else r["family"] or r["name"]].append(r)
    out_dir, made = base / "learning", []
    for k, (title, rows) in enumerate(sorted(fam.items()), 1):
        with contextlib.redirect_stdout(io.StringIO()):
            prop = propose(rows, f)
        slug = re.sub(r"[^a-z0-9]+", "-", dec._fold(title)).strip("-")[:40] or f"nhom-{k}"
        stem = f"hoc-tu-quyet-dinh_{slug}"
        tabs = tables(rows, prop, f)
        files = rec.publish(tabs, out_dir, stem, "Học từ quyết định", title)
        pf = out_dir / f"de-xuat_{slug}.json"
        if prop["state"] == "found":
            pf.write_text(json.dumps(prop["formula"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            files.append(pf.name)
        elif pf.exists():
            pf.unlink()  # an old proposal must not be applied by mistake
        made.append({"title": title, "dir": out_dir, "files": files, "state": prop["state"], "text": rec.markdown(tabs, title, "Học từ quyết định")})
    return made
