"""AmberX screening pipeline - one entry point for the amberx-screen skill.

  python -I amberx.py init    REQ-ID   create runs/REQ-ID/ with the folder layout
  python -I amberx.py prepare REQ-ID   files -> text -> anonymise -> Privacy Gate
  python -I amberx.py status  REQ-ID   what is done, what Claude / the recruiter still owes
  python -I amberx.py score   REQ-ID   validate Claude's output, score, rank, write the report

Output never contains candidate names, contacts or file names: only CAND-NNN ids
and PII categories. Runs live in <repo>/runs/, which is git-ignored.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import anonymize  # noqa: E402
import ingest  # noqa: E402
import score  # noqa: E402

REPO = HERE.parents[3]
LAYOUT = ["01-input/jd", "01-input/cv-raw", "01-input/cv-original", "02-anonymized", "03-config",
          "04-ai-analysis", "06-output/scores", "07-report"]


def run_dir(args) -> Path:
    base = Path(args.runs_dir) if args.runs_dir else REPO / "runs"
    return base / args.req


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
    print("Next: put the JD in 01-input/jd/ and CV files (pdf, docx, txt, md) in 01-input/cv-raw/,")
    print("optionally 01-input/candidates.csv (columns: file,full_name), then run `prepare`.")


def cmd_prepare(args):
    d = run_dir(args)
    if not d.exists():
        sys.exit(f"No run folder {d}; run `init {args.req}` first.")
    jd = ingest.ingest_jd(d)
    print(f"JD: {'01-input/jd/jd.md' if jd else 'MISSING - put the JD file in 01-input/jd/'}")
    for r in ingest.ingest_cvs(d):
        if r["candidate_id"] is None:
            print(f"skip: unsupported file type {r['ext']}")
        elif r["status"] != "ok":
            print(f"{r['candidate_id']}: ingest {r['status']}{' (' + r.get('error', '') + ')' if r.get('error') else ''}")
    results = anonymize.run(d, mask_grad_year=not args.keep_grad_year)
    ok = [r for r in results if r["ai_processing"] == "approved"]
    for r in results:
        extra = f" remaining={r['pii_remaining']}" if r["pii_remaining"] else ""
        print(f"{r['candidate_id']}: removed={r['pii_removed']} categories={r['pii_categories_detected']} "
              f"name_source={r['name_source']} gate={r['ai_processing']}{extra}")
    print(f"\n{len(ok)}/{len(results)} CV passed the Privacy Gate. Claude may read ONLY 02-anonymized/*.ai_cv.md.")


def cmd_status(args):
    d = run_dir(args)
    score.load(d)
    cfg_errs = score.check_config(require_approval=True)
    print("requisition.json:", "OK, approved" if not cfg_errs else "; ".join(cfg_errs))
    jd = d / "01-input" / "jd" / "jd.md"
    print("JD text:", "OK" if jd.exists() else "MISSING")
    rows = []
    for pr in sorted((d / "02-anonymized").glob("CAND-*.privacy_report.json")):
        rep = json.loads(pr.read_text(encoding="utf-8"))
        cid = rep["candidate_id"]
        if rep["ai_processing"] != "approved":
            rows.append(f"{cid}: BLOCKED by Privacy Gate ({', '.join(rep['pii_remaining'])}) - recruiter must fix the source CV")
            continue
        prof = "ok" if not score.check_profile(cid) else "TODO"
        ana = "ok" if (d / "04-ai-analysis" / f"{cid}.json").exists() else "TODO"
        sc = "ok" if (d / "06-output" / "scores" / f"{cid}.score.json").exists() else "-"
        rows.append(f"{cid}: profile={prof} analysis={ana} scored={sc}")
    print("\n".join(rows) if rows else "No CV prepared yet.")


def cmd_score(args):
    d = run_dir(args)
    ranking, problems = score.main(d, require_approval=True)
    for p in problems:
        print("!", p)
    if ranking:
        cfg = json.loads((d / "03-config" / "requisition.json").read_text(encoding="utf-8"))
        print(f"\nReport: {d / '07-report' / (cfg['requisition_id'] + '_bao-cao-cham-diem.md')}")
    else:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-dir", help="folder holding run folders (default: <repo>/runs)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "prepare", "status", "score"):
        p = sub.add_parser(name)
        p.add_argument("req", help="requisition id, e.g. REQ-2026-002")
        if name == "prepare":
            p.add_argument("--keep-grad-year", action="store_true", help="do not mask years in the Education section")
    args = ap.parse_args()
    if not args.req.replace("-", "").isalnum():
        sys.exit("requisition id may contain letters, digits and '-' only")
    {"init": cmd_init, "prepare": cmd_prepare, "status": cmd_status, "score": cmd_score}[args.cmd](args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
