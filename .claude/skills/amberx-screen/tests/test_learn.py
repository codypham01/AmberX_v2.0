"""Learning from decisions: what counts, what is left out, and when a formula change may be proposed. On copies of the
synthetic pilot. Run: python -m unittest discover -s tests"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import amberx  # noqa: E402
import decisions  # noqa: E402
import formula  # noqa: E402
import learn  # noqa: E402
import score  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"
UP, DOWN = ("CAND-001", "CAND-004"), ("CAND-002", "CAND-003")  # CAND-004 scores below CAND-002: a disagreement


class Learn(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.f = formula.load("amberx-default")

    def make(self, name="REQ-1", decide=True):
        d = self.base / name
        shutil.copytree(PILOT, d)
        (d / "06-output/decisions.jsonl").unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            score.main(d, False, self.f)
        if decide:
            for c in UP:
                decisions.record(d, c, "shortlist", "Đủ kinh nghiệm cần thiết", "screening", None, "recruiter")
            for c in DOWN:
                decisions.record(d, c, "reject", "Chưa đủ kinh nghiệm", "screening", None, "recruiter", codes=["experience"])
        return d

    def snapshot(self, d):
        return {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file()}

    # ---- step 1
    def test_a_decision_keeps_what_the_score_was_made_of(self):
        d = self.make(decide=False)
        r = decisions.record(d, "CAND-002", "reject", "Lệch lương nhiều", "screening", None, "recruiter", codes=["salary", "salary"])
        self.assertEqual((r["reason_codes"], r["formula"]), (["salary"], "amberx-default@1"))
        self.assertEqual(len(r["criteria_at_decision"]), 7)
        for bad in ({"decision": "reject", "codes": ["age"]}, {"decision": "shortlist", "codes": ["skills"]}):
            with self.assertRaises(ValueError):
                decisions.record(d, "CAND-002", bad["decision"], "Lý do công việc", "screening", None, "recruiter", codes=bad["codes"])

    def test_an_outcome_needs_a_hire(self):
        d = self.make()
        with self.assertRaises(ValueError):
            decisions.record_outcome(d, "CAND-001", "passed", "recruiter")
        decisions.record(d, "CAND-001", "hired", "Đã bắt đầu làm việc", "onboarding", None, "recruiter")
        for bad in ({"rating": 5}, {"on": "2999-01-01"}, {"on": "x"}):
            with self.assertRaises(ValueError):
                decisions.record_outcome(d, "CAND-001", "passed", "recruiter", **bad)
        decisions.record_outcome(d, "CAND-001", "passed", "recruiter", 3)
        decisions.record_outcome(d, "CAND-001", "not_passed", "recruiter", 1)
        self.assertEqual(decisions.outcomes(d)["CAND-001"]["result"], "not_passed")
        r = learn.read(d)
        self.assertIn("CAND-001", r["down"])
        self.assertNotIn("CAND-001", r["chosen"])

    # ---- step 2
    def test_only_reasons_a_cv_can_show_count(self):
        rec = lambda dc, *codes: {"decision": dc, "reason_codes": list(codes)}  # noqa: E731
        for want, recs in (("turned_down", [rec("reject", "skills")]), ("turned_down", [rec("shortlist"), rec("reject", "salary", "experience")]),
                           (None, [rec("reject", "salary")]), (None, [rec("reject")]), (None, [rec("hold", "skills")]), (None, [{"decision": "reject"}]),
                           ("chosen", [rec("shortlist"), rec("reject", "interview")]), ("chosen", [rec("offer"), rec("declined", "salary")]), (None, [])):
            with self.subTest(recs):
                self.assertEqual(learn.side(recs, None), want)

    def test_agreement_and_surprises(self):
        r = learn.read(self.make())
        self.assertEqual(learn.pairs(learn.totals(r["scores"]), r["chosen"], r["down"]), [1.0, 1.0, 0.0, 1.0])
        self.assertEqual(learn.pairs({"a": 1, "b": 1, "c": None}, ["a", "c"], ["b"]), [0.5])
        self.assertTrue(all(c in UP + DOWN for c, _, _ in learn.surprises(r)))
        self.assertNotIn("CAND-005", r["chosen"] + r["down"])

    def test_report_without_enough_data_proposes_nothing(self):
        d = self.make()
        before = self.snapshot(d)
        old = self.base / "learning" / "de-xuat_sap-consultant-standard-v1.json"
        old.parent.mkdir()
        old.write_text("{}", encoding="utf-8")
        m, = learn.run([d], self.base, self.f)
        self.assertEqual(m["state"], "wait")
        self.assertFalse(old.exists())
        self.assertIn("Chưa đề xuất gì vì chưa đủ dữ liệu", m["text"])
        self.assertEqual(self.snapshot(d), before)
        text = m["text"] + "".join((m["dir"] / f).read_text(encoding="utf-8") for f in m["files"] if f.endswith((".md", ".html")))
        for v in json.loads((d / "01-input/identity_vault.json").read_text(encoding="utf-8")).values():
            self.assertNotIn(v["full_name"], text)

    # ---- step 3
    def test_every_variant_is_a_small_valid_step(self):
        for ref in formula.BUILTIN:
            f = formula.load(ref)
            for change, g in learn.variants(f):
                self.assertEqual(formula.validate(g), [])
                self.assertLessEqual(len(change), 2)
                same = json.loads(json.dumps(g))
                for key, (old, _) in change.items():
                    a, b = key.split(".")
                    same[a][b] = old
                self.assertEqual(same, f)

    def test_a_change_must_help_requisitions_it_was_not_picked_on(self):
        base = [0.6] * 4
        good = learn.pick(base, [[0.7] * 4, [0.6] * 4])
        self.assertTrue(good["ok"])
        self.assertEqual(good["best"], 0)
        self.assertFalse(learn.pick(base, [[1.0, 0.6, 0.6, 0.6], [0.6, 0.6, 0.6, 0.6]])["ok"])  # one lucky requisition
        self.assertFalse(learn.pick(base, [[0.9, 0.9, 0.4, 0.4]])["ok"])  # half of them get worse
        self.assertFalse(learn.pick(base, [[0.61] * 4])["ok"])  # too small to matter
        self.assertIsNone(learn.pick([0.5], [[0.9]]))
        self.assertIsNone(learn.pick(base, []))

    def enough(self, blind="pass"):
        """Three requisitions, a low bar, and one step large enough to change the order."""
        runs = [self.make(f"REQ-{i}") for i in (1, 2, 3)]
        (runs[0] / "10-blind-test").mkdir(exist_ok=True)
        (runs[0] / "10-blind-test/ranks-a.csv").write_text("", encoding="utf-8")
        for target, attr, value in ((learn, "NEED", {**learn.NEED, "decisions": 12}), (learn, "STEPS", [{"unknown.neutral_value": 45}])):
            p = mock.patch.object(target, attr, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(learn.blindtest, "compare", return_value={"verdict": blind})
        p.start()
        self.addCleanup(p.stop)
        return runs

    def test_a_proposal_is_written_but_never_applied(self):
        runs = self.enough()
        before = [self.snapshot(d) for d in runs]
        with mock.patch.object(formula, "_write_state") as state:
            m, = learn.run(runs, self.base, self.f)
            state.assert_not_called()
        self.assertEqual(m["state"], "found")
        g = json.loads((m["dir"] / m["files"][-1]).read_text(encoding="utf-8"))
        self.assertEqual((g["formula_id"], g["based_on"], g["unknown"]["neutral_value"]), ("amberx-default-tuned", "amberx-default@1", 95))
        self.assertEqual(formula.validate(g), [])
        self.assertIn("Đề xuất (chưa áp dụng)", m["text"])
        self.assertIn("CAND-004", m["text"])
        self.assertEqual([self.snapshot(d) for d in runs], before)
        with mock.patch.object(learn, "MOVES_SHOWN", 1):
            self.assertIn("không liệt kê", learn.run(runs, self.base, self.f)[0]["text"])

    def test_no_proposal_without_a_usable_blind_test(self):
        self.assertEqual(learn.run(self.enough("insufficient"), self.base, self.f)[0]["state"], "wait")

    def test_kinds_of_position_are_not_mixed(self):
        a, b = self.make("REQ-1"), self.make("REQ-2")
        p = b / "03-config/requisition.json"
        cfg = json.loads(p.read_text(encoding="utf-8"))
        cfg["scoring_template"] = "Kế toán"
        p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(sorted(m["title"] for m in learn.run([a, b], self.base, self.f)), ["Kế toán", "SAP Consultant - Standard (v1)"])
        self.assertEqual(len(learn.run([a, b], self.base, self.f, one_family=True)), 1)

    def test_commands(self):
        self.make()
        def cli(*a):
            out = io.StringIO()
            args = amberx.parser().parse_args(["--runs-dir", str(self.base), *a])
            with contextlib.redirect_stdout(out):
                args.run(args)
            return out.getvalue()
        self.assertIn("CHECK: no --why code", cli("decide", "REQ-1", "CAND-005", "reject", "--reason", "Chưa phù hợp"))
        self.assertNotIn("CHECK", cli("decide", "REQ-1", "CAND-005", "reject", "--reason", "Lệch lương", "--why", "salary"))
        self.assertIn("Học từ quyết định", cli("learn"))
        cli("decide", "REQ-1", "CAND-001", "hired", "--reason", "Đã đi làm")
        self.assertIn("passed", cli("outcome", "REQ-1", "CAND-001", "passed", "--rating", "4"))
        self.assertIn("Kết quả sau tuyển", cli("learn", "REQ-1"))
        with self.assertRaises(SystemExit):
            cli("learn", "REQ-9")


if __name__ == "__main__":
    unittest.main()
