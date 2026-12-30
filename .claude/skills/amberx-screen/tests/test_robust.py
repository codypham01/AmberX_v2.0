"""One bad file must not stop a run, hidden characters must not hide contacts, and nobody's work is written over.
Run: python -m unittest discover -s tests"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom import minidom

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import amberx  # noqa: E402
import anonymize  # noqa: E402
import blindtest  # noqa: E402
import calls  # noqa: E402
import formula  # noqa: E402
import hiring  # noqa: E402
import office  # noqa: E402
import score  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"


class Run(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / "REQ-2026-001"
        shutil.copytree(PILOT, self.run_dir)

    def edit(self, rel, change):
        p = self.run_dir / rel
        d = json.loads(p.read_text(encoding="utf-8"))
        change(d)
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    def score(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return score.main(self.run_dir, False, formula.load("amberx-default"))

    def test_a_malformed_analysis_fails_alone(self):
        cases = {"no list": lambda a: a.pop("why_not_items"), "plain strings": lambda a: a.update(strengths=["good"]),
                 "unknown word": lambda a: a.update(recommendation="hire"), "no findings": lambda a: a.pop("mandatory_findings"),
                 "bad status": lambda a: a["mandatory_findings"].append({"rule_id": "x", "status": "yes", "note": ""})}
        good = (self.run_dir / "04-ai-analysis/CAND-001.json").read_text(encoding="utf-8")
        for name, change in cases.items():
            with self.subTest(name):
                (self.run_dir / "04-ai-analysis/CAND-001.json").write_text(good, encoding="utf-8")
                self.edit("04-ai-analysis/CAND-001.json", change)
                ranking, problems = self.score()
                self.assertEqual(sorted(ranking), ["CAND-002", "CAND-003", "CAND-004", "CAND-005"])
                self.assertTrue(problems[0].startswith("CAND-001: ai_failed"))

    def test_a_wrong_type_never_stops_the_run(self):
        a = "04-ai-analysis/CAND-001.json"
        for name, change in {"quote without a source": lambda x: x["criterion_assessments"][0]["evidence"][0].pop("provenance"),
                             "quote as text": lambda x: x["criterion_assessments"][0].update(evidence=["abc"]),
                             "assessments as text": lambda x: x.update(criterion_assessments="abc")}.items():
            good = (self.run_dir / a).read_text(encoding="utf-8")
            with self.subTest(name):
                self.edit(a, change)
                ranking, problems = self.score()
                self.assertEqual(len(ranking), 4)
                self.assertTrue(problems[0].startswith("CAND-001: ai_failed"))
            (self.run_dir / a).write_text(good, encoding="utf-8")
        self.edit("02-anonymized/parsed_profiles.json", lambda x: x.update({"CAND-002": "abc"}))
        self.assertEqual(len(self.score()[0]), 4)
        for change in (lambda x: x.update(criteria="abc"), lambda x: x["criteria"].append(None), lambda x: x.update(mandatory_rules="abc"),
                       lambda x: x["mandatory_rules"][0].update(condition="abc")):
            good = (self.run_dir / "03-config/requisition.json").read_text(encoding="utf-8")
            with self.subTest("requisition"):
                self.edit("03-config/requisition.json", change)
                ranking, problems = self.score()
                self.assertFalse(ranking)
                self.assertTrue(problems[0].startswith("requisition.json:"))
            (self.run_dir / "03-config/requisition.json").write_text(good, encoding="utf-8")
        (self.run_dir / "03-config/requisition.json").write_text("{ oops", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "requisition.json.*dòng 1"):
            self.score()

    def test_a_missing_location_is_not_a_failure(self):
        self.edit("04-ai-analysis/CAND-001.json", lambda x: x["criterion_assessments"][0]["evidence"][0].pop("location_hint"))
        ranking, problems = self.score()
        self.assertEqual((len(ranking), problems), (5, []))

    def test_only_a_cv_that_would_change_is_reported(self):
        with contextlib.redirect_stdout(io.StringIO()):
            anonymize.run(self.run_dir)
        self.assertEqual(anonymize.outdated(self.run_dir), [])
        p = self.run_dir / "02-anonymized/CAND-002.ai_cv.md"
        before = (self.run_dir / "02-anonymized/CAND-001.ai_cv.md").stat().st_mtime_ns
        p.write_text(p.read_text(encoding="utf-8") + "\n0912 345 678\n", encoding="utf-8")
        self.assertEqual(anonymize.outdated(self.run_dir), ["CAND-002"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            amberx.warn_outdated_masks(self.run_dir)
        self.assertIn("CAND-002", out.getvalue())
        self.assertNotIn("0912", out.getvalue())
        anonymize.run(self.run_dir)
        self.assertEqual(anonymize.outdated(self.run_dir), [])
        self.assertEqual((self.run_dir / "02-anonymized/CAND-001.ai_cv.md").stat().st_mtime_ns, before)

    def test_graduation_year_choice_is_not_outdated(self):
        anonymize.run(self.run_dir, mask_grad_year=False)
        self.assertEqual(anonymize.outdated(self.run_dir), [])

    def test_an_empty_quote_is_not_evidence(self):
        def empty(a):
            c = next(x for x in a["criterion_assessments"] if x["criterion_id"] == "crit_education")
            c["evidence"] = [{**c["evidence"][0], "quote": " "}]
        self.edit("04-ai-analysis/CAND-001.json", empty)
        self.score()
        s = json.loads((self.run_dir / "06-output/scores/CAND-001.score.json").read_text(encoding="utf-8"))
        self.assertEqual(next(b["match_state"] for b in s["breakdown"] if b["criterion_id"] == "crit_education"), "unknown")

    def test_a_wrong_requisition_is_explained_not_a_crash(self):
        def weights(q):
            q["criteria"][0]["weight_pct"], q["criteria"][1]["weight_pct"] = -10, 70
        cases = {"negative weight": weights, "text weight": lambda q: q["criteria"][0].update(weight_pct="30"),
                 "operator": lambda q: q["mandatory_rules"][0]["condition"].update(op="<="),
                 "no condition": lambda q: q["mandatory_rules"][0].pop("condition"),
                 "bands out of order": lambda q: q["band_thresholds"].update(good=95),
                 "no expected value": lambda q: q["criteria"][0].pop("expected_value")}
        good = (self.run_dir / "03-config/requisition.json").read_text(encoding="utf-8")
        for name, change in cases.items():
            with self.subTest(name):
                (self.run_dir / "03-config/requisition.json").write_text(good, encoding="utf-8")
                self.edit("03-config/requisition.json", change)
                ranking, problems = self.score()
                self.assertEqual(ranking, [])
                self.assertTrue(problems)

    def test_a_filled_rank_sheet_is_kept(self):
        p = blindtest.make_sheet(self.run_dir)
        mine = "candidate_id,rank,comment\nCAND-001,1,\n"
        p.write_text(mine, encoding="utf-8")
        blindtest.make_sheet(self.run_dir)
        self.assertEqual(p.read_text(encoding="utf-8"), mine)

    def test_export_can_tell_the_scores_are_old(self):
        import os
        self.score()
        self.assertEqual(amberx.stale_since_score(self.run_dir), [])
        p = self.run_dir / "03-config/requisition.json"
        later = (self.run_dir / "06-output/ranking.json").stat().st_mtime + 60
        os.utime(p, (later, later))
        self.assertEqual(amberx.stale_since_score(self.run_dir), ["03-config/requisition.json"])

    def test_the_interview_kit_reads_as_words(self):
        text = hiring.kit(json.loads((self.run_dir / "03-config/requisition.json").read_text(encoding="utf-8")))
        self.assertIn("từ 5 năm kinh nghiệm SAP; từ 3 năm kinh nghiệm EAM", text)
        self.assertNotIn("min_", text)


class Hidden(unittest.TestCase):
    FORMS = ("0912\u200b345\u200b678", "0912\u00ad345\u00ad678", "０９１２３４５６７８", "0912\u2007345\u2007678", "a.nguyen\u200b@example.com", "a.nguyen＠example.com")

    def test_contacts_with_hidden_or_full_width_characters_are_masked(self):
        for t in self.FORMS:
            with self.subTest(ascii(t)):
                body, _, name, _ = anonymize.anonymize("CAND-001", f"Họ tên: Trần Văn An\nLiên hệ {t} nhé\nKinh nghiệm\n- SAP PM 2019-2023\n")
                self.assertNotRegex(body, r"345|nguyen|３４５")
                self.assertEqual(anonymize.privacy_gate(body, name), [])
                notes, left = calls.mask("CAND-001", f"Trả lời: gọi lại số {t}\n", "Trần Văn An")
                self.assertNotRegex(notes, r"345|nguyen|３４５")
                self.assertEqual(left, [])

    def test_a_name_split_by_a_hidden_character_is_masked(self):
        body, *_ = anonymize.anonymize("CAND-001", "Họ tên: Trần Văn An\nKinh nghiệm\n- Dự án của Trần\u200b Văn\u00a0An\n")
        self.assertNotIn("Văn", body)

    def test_control_characters_do_not_break_word_or_excel(self):
        with tempfile.TemporaryDirectory() as t:
            office.write_docx([("p", "a\x0bb\x00c"), ("table", [["x"], ["y\x01"]])], Path(t) / "a.docx", "f")
            minidom.parseString(zipfile.ZipFile(Path(t) / "a.docx").read("word/document.xml"))
            wb = office.workbook()
            if wb:
                office.add_sheet(wb, "s", [["x"], ["y\x0b"]])


if __name__ == "__main__":
    unittest.main()
