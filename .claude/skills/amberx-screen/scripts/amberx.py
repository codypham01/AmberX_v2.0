"""AmberX - one entry point for the amberx-screen skill (v2.0).

This machine
  setup                            write amberx.local.json (per machine, git-ignored) if missing
  doctor                           check Python, libraries, OCR, fonts, settings; say what is missing
  formula   show|accept|use REF|save FILE|list   the user's scoring formula (asked and confirmed on first use)

Screening
  init      REQ                    create runs/REQ/ with the folder layout
  prepare   REQ                    files (also folders, ZIPs, scans) -> text -> anonymise -> Privacy Gate
  jdcheck   REQ                    advisory JD check: discriminatory wording, missing info, criteria not in the JD
  status    REQ                    what is done, what Claude / the recruiter still owes
  score     REQ                    validate Claude's output, score, rank, write the markdown report
  trial     REQ FORMULA            score with another formula beside the current result, to compare; changes nothing
  export    REQ                    interactive HTML, Excel, Word, PDF, CSV and the screening call sheet
  calls     REQ [CAND ...]         screening call sheets to fill in; masks the filled ones for Claude
  blindtest REQ                    compare the ranking with recruiters' own blind rankings

Hiring
  jobpost   REQ                    check the job post, write it for LinkedIn, job boards, social media, referrals, website
  kit       REQ                    intake, interview kit and debrief templates for Claude to fill in
  decide    REQ CAND DECISION --reason "..."     record the recruiter's decision (audit log)
  outcome   REQ CAND RESULT        after the hire: passed, not_passed or left, with the manager's rating
  message   REQ CAND KIND          email draft and calendar file for the user to send (call, interview, reject, offer)
  offer     REQ CAND [--approve]   check offer terms (band, probation, minimum wage), estimate take-home

Plan, cost and report
  plan      REQ                    opening date, target date, headcount and salary band
  source    REQ CHANNEL CAND ...   where the CVs came from (--rest: all without a source)
  cost      REQ [CATEGORY]         record a recruiting cost, or list them
  report    [REQ]                  funnel, time, cost and channels, one requisition or all of them (also: funnel)
  learn     [REQ ...]              where scores and decisions disagree; proposes one formula change when there is enough data

Output never contains candidate names, contacts or file names: only CAND-NNN ids
and PII categories. Runs live in <repo>/runs/ (or runs_dir in amberx.local.json),
which is git-ignored.
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# `python -I` keeps the current folder out of the import path, and the user's own site-packages with it. pip
# installs there whenever it may not write to Python's folder, so without this line a library looks missing.
if sys.flags.isolated and Path(site.getusersitepackages()).is_dir():
    sys.path.append(site.getusersitepackages())
import anonymize  # noqa: E402
import blindtest  # noqa: E402
import calls  # noqa: E402
import decisions  # noqa: E402
import export  # noqa: E402
import formula  # noqa: E402
import funnel  # noqa: E402
import hiring  # noqa: E402
import ingest  # noqa: E402
import jdcheck  # noqa: E402
import jobpost  # noqa: E402
import labels  # noqa: E402
import learn  # noqa: E402
import localcfg  # noqa: E402
import offer  # noqa: E402
import office  # noqa: E402
import outreach  # noqa: E402
import plan  # noqa: E402
import recruiting  # noqa: E402
import score  # noqa: E402
from files import read_json

VERSION = "2.0"
REPO = localcfg.REPO
LAYOUT = ["01-input/jd", "01-input/cv-raw", "01-input/cv-original", "02-anonymized", "03-config",
          "04-ai-analysis", "06-output/scores", "07-report", "08-hiring", "09-outbox"]


def run_dir(args) -> Path:
    base = Path(args.runs_dir) if args.runs_dir else localcfg.runs_dir()
    return base / args.req


def need_run(args) -> Path:
    d = run_dir(args)
    if not d.exists():
        sys.exit(f"No run folder {d}; run `init {args.req}` first.")
    return d


def ok(fn, *a, **kw):
    """fn(...), with a ValueError printed as one line instead of a traceback."""
    try:
        return fn(*a, **kw)
    except ValueError as e:
        sys.exit(f"Not done: {e}")


def need_jd(d: Path):
    if not (d / "01-input" / "jd" / "jd.md").exists():
        ok(ingest.ingest_jd, d)


def cmd_setup(args):
    if localcfg.PATH.exists():
        print(f"{localcfg.PATH.name} already exists; edit it to change settings.")
    else:
        t = localcfg.defaults()
        t.pop("_comment", None)
        localcfg.PATH.write_text(json.dumps(t, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {localcfg.PATH} (git-ignored). Fill in company_display_name and")
        print("email_signature if you want them in drafts; leave them empty otherwise.")
    cmd_doctor(args)


def cmd_doctor(args):
    rows, required_ok = [], True

    def line(level, what, detail=""):
        rows.append(f"[{level:<8}] {what}{' - ' + detail if detail else ''}")

    py = sys.version_info
    if py >= (3, 10):
        line("OK", f"Python {platform.python_version()}")
    else:
        required_ok = False
        line("MISSING", f"Python {platform.python_version()}", "need 3.10 or newer")
    for mod, need, why, hint in (
            ("pypdf", True, "read PDF CVs", "pip install pypdf"),
            ("openpyxl", False, "Excel export (CSV is written without it)", "pip install openpyxl"),
            ("reportlab.platypus", False, "PDF export (Word is written without it)", "pip install reportlab pillow"),
            ("pypdfium2", False, "OCR of scanned PDFs (renders pages)", "pip install pypdfium2")):
        try:
            __import__(mod)
            line("OK", mod.split(".")[0], why)
        except ImportError:
            required_ok &= not need
            line("MISSING" if need else "OPTIONAL", mod.split(".")[0], f"{why}; install: {hint}")
    cfg = localcfg.load()
    exe = ingest.find_tesseract(cfg)
    if exe:
        langs = ingest.tesseract_languages(exe)
        want = (cfg.get("ocr") or {}).get("languages", "vie+eng").split("+")
        miss = [l for l in want if l not in langs]
        line("OK" if not miss else "OPTIONAL", "Tesseract OCR",
             "languages ok" if not miss else f"missing language data: {', '.join(miss)} (install the 'vie' traineddata)")
    else:
        hint = {"Windows": "winget install UB-Mannheim.TesseractOCR (tick Vietnamese), or set ocr.tesseract_cmd",
                "Darwin": "brew install tesseract tesseract-lang"}.get(platform.system(), "apt install tesseract-ocr tesseract-ocr-vie")
        line("OPTIONAL", "Tesseract OCR", f"scanned PDFs and image CVs are skipped without it; install: {hint}")
    font = office.find_font()
    line("OK" if font else "OPTIONAL", "Unicode font for PDF export", Path(font).name if font else "no Arial/DejaVu found")
    if localcfg.PATH.exists():
        probs = localcfg.problems(cfg)
        line("OK" if not probs else "FIX", "amberx.local.json", "; ".join(probs))
    try:
        f, confirmed = formula.active(cfg)
        line("OK" if confirmed else "TODO", f"scoring formula {formula.ref_of(f)}",
             "confirmed by the user" if confirmed else "not confirmed yet: run `formula show` with the user before `score`")
    except (ValueError, OSError, json.JSONDecodeError) as e:
        line("FIX", "scoring formula", str(e))
    if not localcfg.PATH.exists():
        line("OPTIONAL", "amberx.local.json", "not created; defaults are used. Run `setup` to create it")
    rd = localcfg.runs_dir(cfg)
    try:
        rd.mkdir(parents=True, exist_ok=True)
        line("OK", "runs folder writable", str(rd))
    except OSError as e:
        required_ok = False
        line("MISSING", "runs folder writable", f"{rd}: {type(e).__name__}")
    if shutil.which("git"):
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", str(rd / "x")], capture_output=True)
        r2 = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", str(localcfg.PATH)], capture_output=True)
        inside = str(rd.resolve()).startswith(str(REPO.resolve()))
        if inside and r.returncode != 0:
            required_ok = False
            line("MISSING", "runs/ is git-ignored", "add runs/ to .gitignore before using real CVs")
        else:
            line("OK", "runs folder is not tracked by git")
        line("OK" if r2.returncode == 0 else "FIX", "amberx.local.json is git-ignored")
    for f in ("SKILL.md", "references/analysis-contract.md", "references/requisition-guide.md",
              "references/requisition.template.json", "references/integrations.md", "references/hiring-workflow.md",
              "references/vn-payroll.json", "assets/report.html", "assets/theme.css",
              "scoring/default.json", "scoring/amberx-evidence.json", "scoring/README.md", "scoring/questionnaire.md"):
        if not (HERE.parent / f).exists():
            required_ok = False
            line("MISSING", f"skill file {f}")
    print(f"AmberX skill v{VERSION} on {platform.system()} {platform.release()}")
    print("\n".join(rows))
    print("\nReady." if required_ok else "\nNot ready: fix the MISSING lines.")
    if not required_ok:
        sys.exit(1)


def cmd_init(args):
    d = run_dir(args)
    for sub in LAYOUT:
        (d / sub).mkdir(parents=True, exist_ok=True)
    tpl = HERE.parent / "references" / "requisition.template.json"
    cfg = d / "03-config" / "requisition.json"
    if not cfg.exists():
        t = json.loads(tpl.read_text(encoding="utf-8"))
        t["requisition_id"] = args.req
        cfg.write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Run folder: {d}")
    print("Next: put the JD in 01-input/jd/ (pdf, docx, txt, md, xlsx; pasted text -> save as a .txt there)")
    print("and the CVs in 01-input/cv-raw/ (pdf, docx, txt, md, png, jpg; sub-folders and .zip files are fine),")
    print("optionally 01-input/candidates.csv (columns: file,full_name), then run `prepare`.")


def cmd_prepare(args):
    d = need_run(args)
    cfg = localcfg.load()
    try:
        print(f"JD: {'01-input/jd/jd.md' if ingest.ingest_jd(d) else 'MISSING - put the JD file in 01-input/jd/'}")
    except ValueError as e:  # the CVs can still be prepared
        print(f"JD: NOT READ - {e}")
    needs_ocr = 0
    for r in ingest.ingest_cvs(d, cfg):
        if r["candidate_id"] is None:
            print(f"skip: {r['status']}" + (f" ({r['ext']})" if r["ext"] != r["status"] else ""))
        elif r["status"] == "needs_ocr":
            needs_ocr += 1
            print(f"{r['candidate_id']}: scanned file, needs OCR - install Tesseract (see `doctor`), then re-run prepare")
        elif r["status"] != "ok":
            print(f"{r['candidate_id']}: ingest {r['status']}{' (' + r.get('error', '') + ')' if r.get('error') else ''}")
        elif r.get("method") == "ocr":
            print(f"{r['candidate_id']}: read by OCR ({r['chars']} chars) - check its ai_cv for OCR errors")
        if r.get("same_as"):
            print(f"{r['candidate_id']}: CHECK - same text as {r['same_as']}, probably the same CV sent twice")
    results = anonymize.run(d, mask_grad_year=not args.keep_grad_year)
    ok = [r for r in results if r["ai_processing"] == "approved"]
    for r in results:
        extra = f" remaining={r['pii_remaining']}" if r["pii_remaining"] else ""
        print(f"{r['candidate_id']}: removed={r['pii_removed']} categories={r['pii_categories_detected']} "
              f"name_source={r['name_source']} gate={r['ai_processing']}{extra}")
        if r["name_source"] == "csv_not_in_cv":
            print(f"{r['candidate_id']}: CHECK - the name in candidates.csv is not in this CV: correct it there, or skim the ai_cv before Claude reads it")
    for r in ok:
        if r.get("lines_to_check"):
            where = ", ".join(f"line {x['line']} ({x['category']})" for x in r["lines_to_check"][:6])
            print(f"{r['candidate_id']}: LOOK FIRST - a person should check its ai_cv at {where} before Claude reads it")
    print(f"\n{len(ok)}/{len(results)} CV passed the Privacy Gate. Claude may read ONLY 02-anonymized/*.ai_cv.md.")
    if needs_ocr:
        print(f"{needs_ocr} scanned CV(s) waiting for OCR.")


def cmd_jdcheck(args):
    d = need_run(args)
    need_jd(d)
    if not (d / "01-input" / "jd" / "jd.md").exists():
        sys.exit("No JD yet: put it in 01-input/jd/ first.")
    cfg_p = d / "03-config" / "requisition.json"
    req = read_json(cfg_p) if cfg_p.exists() else None
    findings = jdcheck.run(d, req, args.req)
    for f in findings:
        print(f"{f['level'].upper():<5} {f['rule']}: {f.get('match') or f.get('message')}")
    blocks = sum(f["level"] == "block" for f in findings)
    print(f"\n{len(findings)} finding(s), {blocks} blocking. Report: 07-report/{args.req}_jd-check.md")


def warn_outdated_masks(d: Path):
    if old := anonymize.outdated(d):
        print(f"CHECK: {', '.join(old)}: masked with older rules, today's rules hide something else. "
              "Run `prepare`, re-check the quotes in those analyses, then `score` and `export`")


def cmd_status(args):
    d = need_run(args)
    warn_outdated_masks(d)
    score.load(d)
    cfg_errs = score.check_config(require_approval=True)
    print("requisition.json:", "OK, approved" if not cfg_errs else "; ".join(cfg_errs))
    jd = d / "01-input" / "jd" / "jd.md"
    print("JD text:", "OK" if jd.exists() else "MISSING")
    print("JD check:", "done" if (d / "07-report" / f"{args.req}_jd-check.md").exists() else "not run")
    latest = decisions.latest(d)
    vault_p = d / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    rows = []
    for cid, v in sorted(vault.items()):
        st = (v.get("ingest") or {}).get("status")
        if st and st != "ok":
            rows.append(f"{cid}: not readable ({st})")
    for pr in sorted((d / "02-anonymized").glob("CAND-*.privacy_report.json")):
        rep = json.loads(pr.read_text(encoding="utf-8"))
        cid = rep["candidate_id"]
        if rep["ai_processing"] != "approved":
            rows.append(f"{cid}: BLOCKED by Privacy Gate ({', '.join(rep['pii_remaining'])}) - recruiter must fix the source CV")
            continue
        prof = "ok" if not score.check_profile(cid) else "TODO"
        ana = "ok" if (d / "04-ai-analysis" / f"{cid}.json").exists() else "TODO"
        sc = "ok" if (d / "06-output" / "scores" / f"{cid}.score.json").exists() else "-"
        dc = latest.get(cid)
        call = {"none": "-", "sheet": "sheet", "ready": "TODO", "stale": "TODO (notes changed)", "done": "ok"}[calls.state(d, cid)]
        rows.append(f"{cid}: profile={prof} analysis={ana} scored={sc} call={call} decision="
                    f"{dc['decision'] + '@' + dc['stage'] if dc else '-'}")
    print("\n".join(rows) if rows else "No CV prepared yet.")


def cmd_formula(args):
    try:
        if args.action == "show":
            f, confirmed = formula.active()
            st = formula.state()
            print(formula.describe(f))
            print("")
            print(f"Đã xác nhận: {st['confirmed_at']}" if confirmed else
                  "CHƯA XÁC NHẬN. Đọc cả hai phần cho người dùng; họ đồng ý thì chạy `formula accept`, "
                  "không đồng ý thì hỏi theo scoring/questionnaire.md.")
        elif args.action == "accept":
            f = formula.accept()
            print(f"Đã ghi: người dùng xác nhận {formula.ref_of(f)} (cả phần khoá cứng và phần đổi được).")
        elif args.action == "use":
            if not args.arg:
                sys.exit("formula use REF, ví dụ: formula use amberx-default")
            f = formula.use(args.arg)
            print(f"Đang dùng {formula.ref_of(f)}. Chưa xác nhận: chạy `formula show`, đọc cho người dùng, rồi `formula accept`.")
        elif args.action == "save":
            if not args.arg:
                sys.exit("formula save FILE.json")
            f = formula.save(Path(args.arg))
            print(f"Đã lưu {formula.ref_of(f)} vào {formula.LOCAL_DIR} (git-ignored) và đặt làm công thức đang dùng.")
            print("Chưa xác nhận: chạy `formula show`, đọc cho người dùng, rồi `formula accept`.")
        else:
            st = formula.state()
            for ref in formula.list_all():
                mark = " (đang dùng" + (", đã xác nhận)" if st["confirmed_ref"] == ref else ", chưa xác nhận)") \
                    if ref == formula.ref_of(formula.load(st["active"])) else ""
                print(ref + mark)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        sys.exit(f"Lỗi công thức: {e}")


def cmd_score(args):
    d = need_run(args)
    warn_outdated_masks(d)
    ranking, problems = score.main(d, require_approval=True, refresh_formula=args.use_active_formula)
    for p in problems:
        print("!", p)
    if ranking:
        cfg = read_json(d / "03-config" / "requisition.json")
        print(f"\nReport: {d / '07-report' / (cfg['requisition_id'] + '_bao-cao-cham-diem.md')}")
        print("Next: `export` for the interactive HTML, Excel, Word, PDF and the screening call sheet.")
    else:
        sys.exit(1)


def cmd_trial(args):
    """Score a run with another formula, beside its own result. The run's scores, formula and decisions stay as they are."""
    d = need_run(args)
    f = ok(formula.load, args.formula)
    score.load(d)
    errs = score.check_config(require_approval=True)
    if errs:
        sys.exit("requisition.json: " + "; ".join(errs))
    now = json.loads((d / "06-output" / "ranking.json").read_text(encoding="utf-8")) if (d / "06-output" / "ranking.json").exists() else []
    out = d / "11-formula-trial" / formula.ref_of(f)
    with score.scored_copy(d, f) as (t, ranking, problems, new):
        for p in problems:
            print("! " + p)
        if not ranking:
            sys.exit(1)
        export.run(t, args.lang or localcfg.load().get("report_language", "vi"))
        shutil.copytree(t / "07-report", out, dirs_exist_ok=True)
    old = {r["candidate_id"]: r for r in now}
    vn = lambda x, sign="": "-" if x is None else f"{x:{sign}.1f}".replace(".", ",").replace("+0,0", "0")  # noqa: E731
    L = [f"# So sánh công thức - {args.req}", "", f"Công thức thử: {f['label']} (`{formula.ref_of(f)}`)", "",
         "| Ứng viên | Hạng hiện tại | Hạng thử | Điểm hiện tại | Điểm thử | Chênh | Xếp vào |", "|---|---:|---:|---:|---:|---:|---|"]
    for k, c in enumerate(ranking, 1):
        was, s = (old.get(c) or {}).get("overall_score"), new[c]["overall_score"]
        L.append(f"| {c} | {(old.get(c) or {}).get('rank', '-')} | {k} | {vn(was)} | {vn(s)} | {vn(None if was is None else s - was, '+')} | {labels.tag(new[c])} |")
    L += ["", "Chỉ để so sánh. Điểm, công thức và quyết định của vị trí này không đổi.", ""]
    (out / "so-sanh.md").write_text("\n".join(L), encoding="utf-8")
    print("\n" + "\n".join(L) + f"\nWritten to {out}")


def stale_since_score(d: Path) -> list[str]:
    """Inputs that are newer than the scores, so a report made now would be out of date."""
    at = (d / "06-output" / "ranking.json").stat().st_mtime
    files = [d / "03-config" / "requisition.json", d / "03-config" / "formula.json", d / "02-anonymized" / "parsed_profiles.json",
             *sorted((d / "02-anonymized").glob("CAND-*.ai_cv.md")), *sorted((d / "04-ai-analysis").glob("CAND-*.json")), *sorted((d / "04-ai-analysis" / "calls").glob("CAND-*.json"))]
    return [p.relative_to(d).as_posix() for p in files if p.exists() and p.stat().st_mtime > at + 1]


def cmd_export(args):
    d = need_run(args)
    if not (d / "06-output" / "ranking.json").exists():
        sys.exit("Nothing scored yet: run `score` first.")
    lang = args.lang or localcfg.load().get("report_language", "vi")
    warn_outdated_masks(d)
    for p in stale_since_score(d):
        print(f"CHECK: {p} changed after the last `score`; these reports still show the old result")
    res = export.run(d, lang)
    print(f"Written to {res['dir']}:")
    for f in res["made"]:
        print(f"  {f}")
    for k, why in res["skipped"].items():
        print(f"  ({k} skipped: {why})")


def cmd_decide(args):
    d = need_run(args)
    by = localcfg.load().get("decided_by_label") or "recruiter"
    try:
        rec = decisions.record(d, args.cand, args.decision, args.reason, args.stage, args.source, by, args.note, args.on, args.why)
    except ValueError as e:
        sys.exit(f"Not recorded: {e}")
    print(f"Recorded: {rec['candidate_id']} {rec['decision']} at {rec['stage']} ({rec['ts']}). "
          f"Log: 06-output/decisions.jsonl")
    if rec["decision"] == "reject" and not rec["reason_codes"]:
        print("CHECK: no --why code, so `learn` leaves this one out. Ask the user which fits: "
              + "; ".join(f"{k} = {v[0]}" for k, v in decisions.REASONS.items()))


def cmd_outcome(args):
    d = need_run(args)
    r = ok(decisions.record_outcome, d, args.cand, args.result, localcfg.load().get("decided_by_label") or "recruiter", args.rating, args.on)
    print(f"Recorded: {r['candidate_id']} {r['result']} ({r['occurred_on']}). Log: 06-output/outcomes.jsonl")


def cmd_learn(args):
    base = Path(args.runs_dir) if args.runs_dir else localcfg.runs_dir()
    runs = [base / q for q in args.reqs] or [r for r in sorted(base.glob("*")) if (r / "06-output" / "decisions.jsonl").exists()]
    if missing := [r.name for r in runs if not (r / "03-config").is_dir()]:
        sys.exit(f"No such run: {', '.join(missing)}")
    f, _ = ok(formula.active)
    made = learn.run(runs, base, f, one_family=bool(args.reqs))
    if not made:
        sys.exit("Nothing to learn from yet: no scored requisition has a recorded decision.")
    for m in made:
        print(m["text"])
        print(f"Written to {m['dir']}: {', '.join(m['files'])}")
        if m["state"] == "found":
            print("PROPOSAL ONLY, nothing changed. Read it to the user; `formula save` only after their yes to this exact change.")
        print()


def cmd_calls(args):
    d = need_run(args)
    if not (d / "06-output" / "ranking.json").exists():
        sys.exit("Nothing scored yet: run `score` first; the questions come from the gaps it finds.")
    data = export.collect(d)
    known = {c["id"]: c for c in data["cands"]}
    bad = [c for c in args.cand if c not in known]
    if bad:
        sys.exit(f"Not scored in this run: {', '.join(bad)}")
    latest = decisions.latest(d)
    chosen = args.cand or [c for c in known if (latest.get(c) or {}).get("decision") not in ("reject", "withdrawn", "declined", "accepted", "hired")][:args.top]
    made = []
    for cid in chosen:
        p = calls.raw_path(d, cid)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(calls.sheet(cid, export.questions_for(known[cid], export.L["vi"], one_line=False)), encoding="utf-8")
            made.append(cid)
    if made:
        print(f"New call sheets in {d / '01-input' / 'calls'}: {', '.join(made)}")
    for cid, st in calls.prepare(d):
        if st == "empty":
            print(f"{cid}: waiting for the recruiter's notes")
        elif st == "ready":
            todo = calls.state(d, cid) != "done"
            print(f"{cid}: notes masked" + (f" - Claude reads 02-anonymized/calls/{cid}.md and writes 04-ai-analysis/calls/{cid}.json"
                                            if todo else ", already assessed"))
        else:
            print(f"{cid}: {st} - remove that from the notes and run `calls` again")


def cmd_blindtest(args):
    d = need_run(args)
    sheet = blindtest.make_sheet(d)
    if not list(sheet.parent.glob("ranks-*.csv")):
        print(f"Sheet: {sheet}")
        print("Each recruiter reads 02-anonymized/*.ai_cv.md, fills in `rank` (1 = best) and saves a copy as")
        print("10-blind-test/ranks-<label>.csv. Do not show them the scores or each other's ranks. Then run this again.")
        return
    if not (d / "06-output" / "ranking.json").exists():
        sys.exit("Nothing scored yet: run `score` first.")
    p, r = blindtest.write_report(d, args.req)
    print(f"{r['verdict'].upper()}: {r['n']} CVs, {r['raters']} raters, AmberX-recruiter "
          f"{r['amber_mean'] if r['amber_mean'] is None else round(r['amber_mean'], 2)}, recruiter-recruiter "
          f"{r['between_mean'] if r['between_mean'] is None else round(r['between_mean'], 2)}")
    print(f"Report: {p}")


def cmd_report(args):
    if args.req:
        d = need_run(args)
        runs, base, stem, title = [d], d / "07-report", f"{args.req}_recruiting", args.req
    else:
        base = Path(args.runs_dir) if args.runs_dir else localcfg.runs_dir()
        runs = [r for r in sorted(base.glob("*")) if (r / "01-input" / "identity_vault.json").exists()]
        if not runs:
            sys.exit("No run with candidates yet.")
        stem, title = "recruiting-all", "tất cả vị trí"
    text, made = recruiting.write(runs, base, stem, title)
    print(text)
    print(f"Written to {base}: {', '.join(made)}")


def cmd_plan(args):
    p = ok(plan.update, need_run(args), args.opened, args.target, args.headcount, args.salary_min, args.salary_max, args.basis)
    print(json.dumps(p, ensure_ascii=False, indent=2))


def cmd_jobpost(args):
    d = need_run(args)
    need_jd(d)
    found, made = ok(jobpost.run, d, localcfg.load().get("company_display_name") or "")
    for lv, m in found:
        print(f"{lv.upper():<5} {m}")
    if made:
        print(f"Ready to copy, in {jobpost.source_path(d).parent / 'job-post'}: {', '.join(made)}\nNothing was posted.")
    else:
        print(f"No post written. Content file: {jobpost.source_path(d)}")


def cmd_offer(args):
    d = need_run(args)
    by = (localcfg.load().get("decided_by_label") or "recruiter") if args.approve else None
    found, approved, created = ok(offer.run, d, args.cand, by)
    if created:
        print(f"Created {offer.path(d, args.cand)}: fill in the terms the user gives, then run this again.")
        return
    for lv, m in found:
        print(f"{lv.upper():<5} {m}")
    print(f"{args.cand}: {'APPROVED' if approved else 'not approved yet'}. Report: 07-report/{args.cand}_offer.md")


def cmd_cost(args):
    d = need_run(args)
    if args.void:
        ok(recruiting.void_cost, d, args.void)
    elif args.category:
        ok(recruiting.add_cost, d, args.category, args.amount, args.hours, args.rate, args.channel, args.on, args.note)
    rows = recruiting.costs(d)
    for r in rows:
        print(f"{r['id']:>3}  {r['date']}  {r['category']:<17} {plan.money(r['amount']):>20}  {r.get('channel') or '-'}  {r.get('note') or ''}")
    print(f"Total: {plan.money(sum(r['amount'] for r in rows))}")


def cmd_source(args):
    d = need_run(args)
    cids = sorted(c for c in funnel.vault(d) if c not in funnel.sources(d)) if args.rest else args.cand
    print(f"{ok(recruiting.set_source, d, args.source, cids)} candidate(s): {args.source}")


def cmd_message(args):
    d = need_run(args)
    cfg = localcfg.load()
    req_p = d / "03-config" / "requisition.json"
    job = read_json(req_p).get("job_title", "") if req_p.exists() else ""
    if not job:
        sys.exit("requisition.json has no job_title yet.")
    try:
        r = outreach.draft(d, args.cand, args.kind, cfg, job, args.lang or cfg.get("report_language") or "vi", args.at,
                           args.minutes, args.where, args.replace, REPO / "amberx.local" / "templates")
    except ValueError as e:
        sys.exit(f"Not written: {e}")
    print(f"Draft for the user in {outreach.outbox(d)}: {', '.join(r['files'])}")
    if r["when"]:
        print(f"Time: {r['when']}")
    for c in r["check"]:
        print(f"CHECK: {c}")
    print("Nothing was sent. The files hold a real name and address: the user opens and sends them, Claude does not read them.")


def cmd_kit(args):
    d = need_run(args)
    made = hiring.run(d)
    print("Created:" if made else "Nothing new to create (existing files are kept).")
    for f in made:
        print(f"  {f}")


def candidate(text: str) -> str:
    """CAND-003, also when typed as cand-003. File names ignore case on Windows and the logs do not."""
    cid = text.strip().upper()
    if not re.fullmatch(r"CAND-\d{3,}", cid):
        raise argparse.ArgumentTypeError(f"{text!r} is not a candidate id like CAND-003")
    return cid


def requisition(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text):
        raise argparse.ArgumentTypeError("a requisition id holds letters, digits and '-' only")
    return text


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="amberx", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-dir", help="folder holding run folders (default: runs_dir in amberx.local.json, else <repo>/runs)")
    ap.add_argument("--version", action="version", version=f"amberx-screen {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def command(name, run, req=True, aliases=()):
        p = sub.add_parser(name, aliases=aliases)
        p.set_defaults(run=run)
        if req:
            p.add_argument("req", type=requisition, help="requisition id, e.g. REQ-2026-002")
        return p

    one = {"type": candidate, "help": "candidate id, e.g. CAND-003"}
    day = "a date like 2027-01-15"

    # this machine and the formula
    command("setup", cmd_setup, req=False)
    command("doctor", cmd_doctor, req=False)
    p = command("formula", cmd_formula, req=False)
    p.add_argument("action", choices=("show", "accept", "use", "save", "list"))
    p.add_argument("arg", nargs="?", help="formula ref for `use` (e.g. amberx-default), JSON file for `save`")

    # screening
    command("init", cmd_init)
    p = command("prepare", cmd_prepare)
    p.add_argument("--keep-grad-year", action="store_true", help="do not mask years in the Education section")
    command("jdcheck", cmd_jdcheck)
    command("status", cmd_status)
    p = command("score", cmd_score)
    p.add_argument("--use-active-formula", action="store_true",
                   help="re-score this run with the user's current formula instead of the one saved in the run")
    p = command("trial", cmd_trial)
    p.add_argument("formula", help="formula ref, e.g. amberx-evidence")
    p.add_argument("--lang", choices=("vi", "en"))
    p = command("export", cmd_export)
    p.add_argument("--lang", choices=("vi", "en"), help="report language (default: report_language setting)")
    p = command("calls", cmd_calls)
    p.add_argument("cand", nargs="*", type=candidate, help="default: the first --top in the ranking, without rejected ones")
    p.add_argument("--top", type=int, default=10)
    command("blindtest", cmd_blindtest)

    # hiring
    command("jobpost", cmd_jobpost)
    command("kit", cmd_kit)
    p = command("decide", cmd_decide)
    p.add_argument("cand", **one)
    p.add_argument("decision", choices=decisions.DECISIONS)
    p.add_argument("--reason", required=True, help="job-related reason; no names, contacts or protected attributes")
    p.add_argument("--stage", default="screening", choices=decisions.STAGES)
    p.add_argument("--source", choices=decisions.SOURCES, help="channel the CV came from")
    p.add_argument("--note")
    p.add_argument("--why", nargs="+", choices=decisions.REASONS, metavar="CODE", help=f"for reject, hold, declined, withdrawn: {', '.join(decisions.REASONS)}")
    p.add_argument("--on", help=f"the day it happened, if not today: {day}")
    p = command("outcome", cmd_outcome)
    p.add_argument("cand", **one)
    p.add_argument("result", choices=decisions.RESULTS)
    p.add_argument("--rating", type=int, help="the manager's rating, 1 to 4")
    p.add_argument("--on", help=day)
    p = command("message", cmd_message)
    p.add_argument("cand", **one)
    p.add_argument("kind", choices=outreach.KINDS)
    p.add_argument("--at", help='local time of the call or interview: "2027-01-15 14:00"')
    p.add_argument("--minutes", type=int)
    p.add_argument("--where", default="", help="place or meeting link")
    p.add_argument("--lang", choices=("vi", "en"))
    p.add_argument("--replace", action="store_true", help="write an existing draft again")
    p = command("offer", cmd_offer)
    p.add_argument("cand", **one)
    p.add_argument("--approve", action="store_true", help="only after the user has said yes to these exact terms")

    # plan, cost and report
    p = command("plan", cmd_plan)
    p.add_argument("--opened", help=f"day the requisition was opened: {day}")
    p.add_argument("--target", help=f"day it should be filled by: {day}")
    p.add_argument("--headcount", type=int)
    p.add_argument("--salary-min", type=int, help="approved band, per month, full VND")
    p.add_argument("--salary-max", type=int)
    p.add_argument("--basis", choices=plan.BASES)
    p = command("source", cmd_source)
    p.add_argument("source", choices=decisions.SOURCES)
    p.add_argument("cand", nargs="*", type=candidate)
    p.add_argument("--rest", action="store_true", help="every candidate without a source yet")
    p = command("cost", cmd_cost)
    p.add_argument("category", nargs="?", choices=recruiting.CATEGORIES)
    p.add_argument("--amount", type=float, help="VND")
    p.add_argument("--hours", type=float)
    p.add_argument("--rate", type=float, help="cost of one hour, VND")
    p.add_argument("--channel", choices=decisions.SOURCES)
    p.add_argument("--on", help=day)
    p.add_argument("--note", default="")
    p.add_argument("--void", type=int, metavar="ID", help="cancel an entry")
    p = command("report", cmd_report, req=False, aliases=["funnel"])
    p.add_argument("req", nargs="?", type=requisition, help="requisition id; leave out for all of them")
    p = command("learn", cmd_learn, req=False)
    p.add_argument("reqs", nargs="*", type=requisition, help="requisitions of the same kind; leave out to group them by scoring_template")
    return ap


def main():
    args = parser().parse_args()
    args.run(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
