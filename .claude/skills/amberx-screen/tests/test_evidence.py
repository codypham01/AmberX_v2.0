"""The draft evidence formula: levels, location kept out of the score, call groups, and the trial command.
On a copy of the synthetic pilot. Run: python -m unittest discover -s tests"""
import contextlib
import copy
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import amberx  # noqa: E402
import export  # noqa: E402
import formula  # noqa: E402
import score  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"
LEVELS = json.loads((Path(__file__).parent / "evidence_levels.json").read_text(encoding="utf-8"))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / "REQ-2026-001"
        shutil.copytree(PILOT, self.run_dir)
        self.f = formula.load("amberx-evidence")

    def add_levels(self, change=None):
        for cid, (exp, tech) in copy.deepcopy(LEVELS).items():
            p = self.run_dir / f"04-ai-analysis/{cid}.json"
            a = json.loads(p.read_text(encoding="utf-8"))
            by = {c["criterion_id"]: c for c in a["criterion_assessments"]}
            by["crit_experience"]["depth"], by["crit_technical"]["depth"] = exp, tech
            if change:
                change(cid, by)
            p.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")

    def score(self, f=None):
        with contextlib.redirect_stdout(io.StringIO()):
            ranking, self.problems = score.main(self.run_dir, require_approval=False, formula=f or self.f)
        out = {c: json.loads((self.run_dir / f"06-output/scores/{c}.score.json").read_text(encoding="utf-8")) for c in ranking}
        return ranking, out

    def raw(self, s, crit="crit_experience"):
        return next(b["raw_score"] for b in s["breakdown"] if b["criterion_id"] == crit)

    def test_self_claimed_years_are_worth_less_than_shown_work(self):
        self.add_levels()
        _, s = self.score()
        self.assertEqual(self.raw(s["CAND-004"]), 50)  # "8 years", nothing behind it
        self.assertEqual(self.raw(s["CAND-002"]), 85)  # fewer years, own responsibility

    def test_more_years_earn_no_bonus(self):
        self.add_levels()
        _, a = self.score()
        p = self.run_dir / "02-anonymized/parsed_profiles.json"
        prof = json.loads(p.read_text(encoding="utf-8"))
        prof["CAND-001"].update(sap_years=30, eam_years=30)
        p.write_text(json.dumps(prof), encoding="utf-8")
        _, b = self.score()
        self.assertEqual(self.raw(a["CAND-001"]), self.raw(b["CAND-001"]))

    def test_location_never_moves_the_score_but_is_asked_first(self):
        self.add_levels()
        _, a = self.score()
        self.assertEqual(a["CAND-005"]["group"], "call_clarify")
        self.assertEqual([x["match_state"] for x in a["CAND-005"]["logistics"]], ["not_matched"])
        self.add_levels(lambda cid, by: by["crit_location"].update(match_state="matched") if cid == "CAND-005" else None)
        _, b = self.score()
        self.assertEqual(a["CAND-005"]["overall_score"], b["CAND-005"]["overall_score"])
        self.assertEqual(b["CAND-005"]["group"], "call_first")

    def test_groups_and_order(self):
        self.add_levels()
        ranking, s = self.score()
        self.assertEqual(s["CAND-001"]["group"], "call_first")
        self.assertEqual(s["CAND-003"]["group"], "not_fit")
        self.assertEqual(s["CAND-004"]["group"], "call_clarify")
        order = [score.GROUPS.index(s[c]["group"]) for c in ranking]
        self.assertEqual(order, sorted(order))
        self.assertEqual(len(ranking), 5)  # nobody is dropped

    def test_an_invented_quote_falls_back_to_mentioned(self):
        def fake(cid, by):
            if cid == "CAND-004":
                by["crit_experience"]["depth"] = [{"item": k, "level": "proven", "quote": "Led 9 rollouts", "last_used": 2026} for k in ("sap_years", "eam_years")]
        self.add_levels(fake)
        _, s = self.score()
        self.assertEqual(self.raw(s["CAND-004"]), 50)

    def test_an_analysis_without_levels_is_refused_only_by_this_formula(self):
        ranking, _ = self.score()
        self.assertEqual(ranking, [])
        self.assertTrue(any("depth" in p for p in self.problems))
        self.assertEqual(len(self.score(formula.load("amberx-default"))[0]), 5)

    def test_levels_do_not_change_the_default_formula(self):
        f = formula.load("amberx-default")
        _, a = self.score(f)
        self.add_levels()
        _, b = self.score(f)
        self.assertEqual(a, b)

    def test_invariants_and_weights(self):
        self.add_levels()
        _, s = self.score()
        for cid, x in s.items():
            with self.subTest(cid):
                self.assertAlmostEqual(sum(b["weight_pct"] for b in x["breakdown"]), 100, delta=0.3)
                self.assertNotIn("❌", (self.run_dir / "07-report/REQ-2026-001_bao-cao-cham-diem.md").read_text(encoding="utf-8").split("## 4.")[1])

    def test_exports_show_groups_levels_and_what_to_ask(self):
        self.add_levels()
        self.score()
        (self.run_dir / "03-config/formula.json").write_text(json.dumps(self.f), encoding="utf-8")
        out = export.run(self.run_dir, "vi")["dir"]
        html = (out / "REQ-2026-001_report.html").read_text(encoding="utf-8")
        data = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))
        c = next(x for x in data["cands"] if x["id"] == "CAND-005")
        self.assertEqual((c["band"], len(c["askFirst"]), len(data["criteria"])), ("call_clarify", 1, 6))
        self.assertIn("Gọi để hỏi rõ", (out / "REQ-2026-001_ranking.csv").read_text(encoding="utf-8-sig"))
        self.assertIn("Hỏi trước: Địa điểm", (out / "REQ-2026-001_screening-call-sheet.md").read_text(encoding="utf-8"))

    def test_trial_leaves_the_run_as_it_was(self):
        self.add_levels()
        p = self.run_dir / "03-config/requisition.json"
        p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "approval": {"approved_at": "2026-12-30"}}), encoding="utf-8")
        self.score(formula.load("amberx-default"))
        snap = lambda: {p.relative_to(self.run_dir): p.read_bytes() for p in self.run_dir.rglob("*") if p.is_file() and "11-formula-trial" not in p.parts}  # noqa: E731
        before = snap()
        with contextlib.redirect_stdout(io.StringIO()):
            args = amberx.parser().parse_args(["--runs-dir", str(self.run_dir.parent), "trial", "REQ-2026-001", "amberx-evidence"])
            args.run(args)
        self.assertEqual(before, snap())
        self.assertTrue((self.run_dir / "11-formula-trial/amberx-evidence@1/so-sanh.md").exists())

    def test_formula_block_is_checked(self):
        for change in ({"evidence": {"mentioned": 90, "dated": 70, "owned": 85, "proven": 100}}, {"groups": {"call_first_min": 50, "backup_min": 70}},
                       {"evidence": {"mentioned": 50}}):
            with self.subTest(change):
                self.assertTrue(formula.validate({**self.f, **change}))


if __name__ == "__main__":
    unittest.main()
