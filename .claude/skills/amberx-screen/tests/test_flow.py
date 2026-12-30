"""Calls, unknown policies, blind test, funnel and the HTML export, on a copy of the synthetic pilot.
Run: python -m unittest discover -s tests"""
import contextlib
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
import blindtest  # noqa: E402
import calls  # noqa: E402
import decisions  # noqa: E402
import export  # noqa: E402
import formula  # noqa: E402
import funnel  # noqa: E402
import score  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"
CID = "CAND-004"  # the thin CV: 1 of 7 criteria has data


class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name) / "REQ-2026-001"
        shutil.copytree(PILOT, self.run_dir)
        self.f = formula.load("amberx-default")
        self.score()

    def tearDown(self):
        self.tmp.cleanup()

    def score(self, f=None):
        with contextlib.redirect_stdout(io.StringIO()):
            ranking, self.problems = score.main(self.run_dir, require_approval=False, formula=f or self.f)
        return ranking

    def result(self, cid=CID):
        return json.loads((self.run_dir / "06-output" / "scores" / f"{cid}.score.json").read_text(encoding="utf-8"))

    def edit(self, rel, fn):
        p = self.run_dir / rel
        d = json.loads(p.read_text(encoding="utf-8"))
        fn(d)
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    def call(self, notes, analysis, cid=CID):
        p = calls.raw_path(self.run_dir, cid)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(notes, encoding="utf-8")
        got = dict(calls.prepare(self.run_dir))[cid]
        if analysis:
            a = calls.analysis_path(self.run_dir, cid)
            a.parent.mkdir(parents=True, exist_ok=True)
            a.write_text(json.dumps({"candidate_id": cid, **analysis}, ensure_ascii=False), encoding="utf-8")
        return got

    # ---- calls
    NOTES = ("Trả lời: Làm bảo trì cho nhà máy thép Hoà Phát 2019-2022, vai trò lead\n"
             "Lương mong muốn: 45 triệu net\nCó thể đi làm từ: 01/02/2027\n")

    def test_empty_sheet_is_not_filled(self):
        self.assertFalse(calls.is_filled(calls.sheet(CID, ["Hỏi thêm về ngành"])))
        self.assertTrue(calls.is_filled(calls.sheet(CID, ["x"]) + "ghi tự do"))

    def test_notes_are_masked_and_dates_kept(self):
        self.assertEqual(self.call(self.NOTES + "Ghi: Phạm Quốc Vinh, 0904 44 40 04, 34 tuổi, đã kết hôn\n", None), "ready")
        out = calls.masked_path(self.run_dir, CID).read_text(encoding="utf-8")
        for s in ("Vinh", "0904", "34", "kết hôn"):
            self.assertNotIn(s, out)
        self.assertIn("01/02/2027", out)

    def test_call_fills_gap(self):
        before = self.result()
        self.call(self.NOTES, {"criterion_updates": [{"criterion_id": "crit_industry", "match_state": "matched",
                  "assessment": "Có kinh nghiệm sản xuất thép.", "quotes": ["nhà máy thép Hoà Phát 2019-2022"]}],
                  "logistics": {"expected_salary": "45 triệu net"}})
        self.score()
        r = self.result()
        self.assertEqual(self.problems, [])
        self.assertGreater(r["overall_score"], before["overall_score"])
        self.assertEqual(r["before_call"]["overall_score"], before["overall_score"])
        self.assertEqual((r["before_call"]["known_criteria"], r["known_criteria"]), ("1/7", "2/7"))
        self.assertEqual(r["call"]["logistics"], {"expected_salary": "45 triệu net"})

    def test_claim_capped_when_evidence_required(self):
        self.call(self.NOTES, {"criterion_updates": [{"criterion_id": "crit_certification", "match_state": "matched",
                  "assessment": "x", "quotes": ["vai trò lead"]}]})
        self.score()
        item = next(i for i in self.result()["breakdown"] if i["criterion_id"] == "crit_certification")
        self.assertEqual(item["raw_score"], 70)

    def test_invented_quote_changes_nothing(self):
        before = self.result()["overall_score"]
        self.call(self.NOTES, {"criterion_updates": [{"criterion_id": "crit_industry", "match_state": "matched",
                  "assessment": "x", "quotes": ["10 năm ở điện lực"]}], "logistics": {"expected_salary": "90 triệu"}})
        self.score()
        self.assertEqual(self.result()["overall_score"], before)
        self.assertEqual(self.result()["call"]["logistics"], {})

    def test_contradiction_is_flagged_not_applied(self):
        before = self.result("CAND-001")["overall_score"]
        self.call("Trả lời: chưa từng làm S/4HANA thật\n", {"criterion_updates": [{"criterion_id": "crit_technical",
                  "match_state": "not_matched", "assessment": "x", "quotes": ["chưa từng làm S/4HANA"]}]}, "CAND-001")
        self.score()
        r = self.result("CAND-001")
        self.assertEqual(r["overall_score"], before)
        self.assertEqual(len(r["call"]["conflicts"]), 1)

    def test_bad_call_file_falls_back_to_cv(self):
        before = self.result()["overall_score"]
        self.call(self.NOTES, {"overall_score": 99})
        self.score()
        self.assertEqual(self.result()["overall_score"], before)
        self.assertTrue(any("cuộc gọi" in p for p in self.problems))

    # ---- scoring
    def test_exclude_policy_per_criterion(self):
        self.edit("03-config/requisition.json", lambda d: [c.update(unknown_score_policy="exclude_and_renormalize") for c in d["criteria"]])
        self.score()
        r = self.result()
        known = [i for i in r["breakdown"] if i["match_state"] != "unknown"]
        self.assertAlmostEqual(r["overall_score"], sum(i["raw_score"] * i["weight_pct"] for i in known) / sum(i["weight_pct"] for i in known), 1)

    def test_zero_criterion_counts_when_others_excluded(self):
        def mix(d):
            for c in d["criteria"]:
                c["unknown_score_policy"] = "zero" if c["criterion_id"] == "crit_industry" else "exclude_and_renormalize"
        self.edit("03-config/requisition.json", mix)
        self.score()
        r = self.result()
        known = [i for i in r["breakdown"] if i["match_state"] != "unknown"]
        want = sum(i["raw_score"] * i["weight_pct"] for i in known) / (sum(i["weight_pct"] for i in known) + 15)
        self.assertAlmostEqual(r["overall_score"], want, 1)

    def test_unknown_policy_name_is_refused(self):
        self.edit("03-config/requisition.json", lambda d: d["criteria"][0].update(unknown_score_policy="neutrall"))
        self.assertEqual(self.score(), [])
        self.assertIn("unknown_score_policy", self.problems[0])

    def test_contact_in_ai_output_is_masked(self):
        self.edit("04-ai-analysis/CAND-001.json", lambda d: d.update(recommendation_rationale="gọi 0901 11 10 01"))
        self.score()
        self.assertNotIn("0901", (self.run_dir / "07-report" / "REQ-2026-001_bao-cao-cham-diem.md").read_text(encoding="utf-8"))

    # ---- blind test
    def test_spearman(self):
        a = {"a": 1, "b": 2, "c": 3, "d": 4}
        self.assertAlmostEqual(blindtest.spearman(a, a), 1)
        self.assertAlmostEqual(blindtest.spearman(a, {"a": 4, "b": 3, "c": 2, "d": 1}), -1)
        self.assertIsNone(blindtest.spearman(a, dict.fromkeys(a, 1)))

    def test_blind_sheet_shows_no_result(self):
        text = blindtest.make_sheet(self.run_dir).read_text(encoding="utf-8-sig")
        self.assertEqual(text.splitlines()[0], "candidate_id,rank,comment")
        self.assertNotIn("99", text)

    def test_small_blind_test_gives_no_verdict(self):
        d = blindtest.make_sheet(self.run_dir).parent
        for who in ("a", "b"):
            (d / f"ranks-{who}.csv").write_text("candidate_id;rank;comment\n" + "".join(f"CAND-00{i};{i};\n" for i in range(1, 6)), encoding="utf-8")
        _, r = blindtest.write_report(self.run_dir, "REQ-2026-001")
        self.assertEqual((r["verdict"], r["n"], r["between_mean"]), ("insufficient", 5, 1))

    # ---- funnel
    def test_funnel_counts_furthest_step(self):
        rec = lambda c, d, s: decisions.record(self.run_dir, c, d, "Đủ kinh nghiệm EAM", s, "linkedin", "recruiter")  # noqa: E731
        rec("CAND-001", "shortlist", "screening")
        rec("CAND-001", "offer", "offer")
        rec("CAND-002", "shortlist", "screening")
        rec("CAND-002", "reject", "interview")
        rec("CAND-003", "reject", "screening")
        self.assertEqual([n for _, n in funnel.collect([self.run_dir])["steps"]], [5, 5, 2, 2, 1, 0, 0])

    # ---- HTML
    def test_html_is_offline_safe_and_nameless(self):
        self.edit("04-ai-analysis/CAND-001.json", lambda d: d["strengths"][0].update(text="</script><img src=x onerror=alert(1)>"))
        self.score()
        html = (export.run(self.run_dir, "vi")["dir"] / "REQ-2026-001_report.html").read_text(encoding="utf-8")
        self.assertNotIn("</script><img", html)
        self.assertNotRegex(html, r"(?:src|href)\s*=\s*[\"']?https?:")
        for v in json.loads((self.run_dir / "01-input" / "identity_vault.json").read_text(encoding="utf-8")).values():
            self.assertNotIn(v["full_name"], html)
        data = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))
        self.assertEqual(len(data["cands"]), 5)


if __name__ == "__main__":
    unittest.main()
