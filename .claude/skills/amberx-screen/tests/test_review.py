"""Bugs found in the 2026-12-30 review, and the shared words and look of the exports. Run: python -m unittest discover -s tests"""
import csv
import datetime as dt
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import amberx  # noqa: E402
import anonymize  # noqa: E402
import decisions  # noqa: E402
import export  # noqa: E402
import formula  # noqa: E402
import funnel  # noqa: E402
import ingest  # noqa: E402
import labels  # noqa: E402
import office  # noqa: E402
import plan  # noqa: E402
import recruiting  # noqa: E402
import score  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"


class Intake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name)
        for d in ("01-input/cv-raw", "01-input/jd", "02-anonymized"):
            (self.run_dir / d).mkdir(parents=True)

    def test_locked_zip_does_not_stop_the_other_cvs(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("a.txt", "hello " * 60)
        raw = bytearray(b.getvalue())
        raw[6] |= 1  # the "encrypted" flag, in both headers
        raw[raw.find(b"PK\x01\x02") + 8] |= 1
        (self.run_dir / "01-input/cv-raw/a.zip").write_bytes(raw)
        (self.run_dir / "01-input/cv-raw/b.txt").write_text("Full name: Tran Van A\n" + "work " * 60, encoding="utf-8")
        got = ingest.ingest_cvs(self.run_dir)
        self.assertEqual([r["status"] for r in got if r["candidate_id"]], ["ok"])
        self.assertIn("password", next(r["status"] for r in got if not r["candidate_id"]))

    def test_names_from_a_vietnamese_excel_csv(self):
        (self.run_dir / "01-input/candidates.csv").write_text("file;full_name\nb.txt;Trần Văn A\n", encoding="utf-8-sig")
        self.assertEqual(anonymize.load_csv_names(self.run_dir, {"CAND-001": {"source_file": "b.txt"}}), {"CAND-001": "Trần Văn A"})

    def test_unreadable_jd_is_said_not_accepted(self):
        for name, data in (("x.docx", b"broken"), ("x.txt", b"  \n")):
            with self.subTest(name):
                p = self.run_dir / "01-input/jd" / name
                p.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "JD file"):
                    ingest.ingest_jd(self.run_dir)
                self.assertFalse((self.run_dir / "01-input/jd/jd.md").exists())
                p.unlink()

    def test_candidate_ids_are_one_spelling(self):
        self.assertEqual(amberx.parser().parse_args(["offer", "REQ-1", "cand-003"]).cand, "CAND-003")
        for bad in ("CAND-1", "../CAND-001", "x"):
            with self.subTest(bad), mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                amberx.parser().parse_args(["offer", "REQ-1", bad])


class Hires(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name)
        (self.run_dir / "01-input").mkdir()
        (self.run_dir / "02-anonymized").mkdir()
        (self.run_dir / "01-input/identity_vault.json").write_text('{"CAND-001": {"received_at": "2026-11-01"}}', encoding="utf-8")
        (self.run_dir / "02-anonymized/CAND-001.privacy_report.json").write_text("{}", encoding="utf-8")
        plan.update(self.run_dir, opened="2026-11-01")

    def decide(self, *what):
        for d in what:
            decisions.record(self.run_dir, "CAND-001", d, "Lý do công việc", "offer", None, "r", None, "2026-11-20")
        r = recruiting.collect([self.run_dir], dt.date(2026, 12, 1))
        return r["reqs"][0]["filled"], r["hires"]

    def test_started_without_a_recorded_acceptance_fills_the_job(self):
        self.assertEqual(self.decide("hired"), (True, 1))

    def test_accepted_then_withdrawn_leaves_it_open(self):
        self.assertEqual(self.decide("accepted", "withdrawn"), (False, 0))


class Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import contextlib
        import shutil
        cls.tmp = tempfile.TemporaryDirectory()
        cls.run_dir = Path(cls.tmp.name) / "REQ-2026-001"
        shutil.copytree(PILOT, cls.run_dir)
        with contextlib.redirect_stdout(io.StringIO()):
            score.main(cls.run_dir, require_approval=False, formula=formula.load("amberx-default"))
        for d in decisions.DECISIONS:
            decisions.record(cls.run_dir, "CAND-001", d, "Đủ kinh nghiệm", "offer", "linkedin", "r")
        cls.out = export.run(cls.run_dir, "vi")["dir"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_code_has_a_word(self):
        self.assertEqual(set(labels.WORDS["decision"]), set(decisions.DECISIONS))
        self.assertEqual(set(labels.WORDS["stage"]), set(decisions.STAGES))
        self.assertEqual(set(labels.WORDS["channel"]) - {"unknown"}, set(decisions.SOURCES))
        self.assertEqual(set(labels.WORDS["band"]), set(score.BAND_VI))
        self.assertEqual(set(labels.WORDS["mandatory"]), set(score.MSTAT_VI))
        self.assertLessEqual(score.STATES, set(labels.WORDS["state"]))
        html = (self.out / "REQ-2026-001_report.html").read_text(encoding="utf-8")
        words = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))["words"]
        self.assertEqual(set(words["decision"]), set(decisions.DECISIONS))
        self.assertNotIn("__AMBERX", html)

    def text(self, name):
        p = self.out / name
        if name.endswith(".csv"):
            return " ".join(x for r in csv.reader(p.open(encoding="utf-8-sig")) for x in r)
        with zipfile.ZipFile(p) as z:
            parts = [n for n in z.namelist() if n.endswith(".xml")]
            for n in parts:
                ET.fromstring(z.read(n))  # every part is well-formed
            return " ".join(t.text or "" for n in parts for t in ET.fromstring(z.read(n)).iter() if t.tag.endswith("}t"))

    def test_people_never_see_a_raw_code(self):
        for name in ("REQ-2026-001_report.docx", "REQ-2026-001_ranking.xlsx", "REQ-2026-001_ranking.csv"):
            text = self.text(name)
            for code in ("matched", "needs_review", "failed_hard", "cv_explicit", "validation_needed", "excellent", "passed"):
                with self.subTest(name=name, code=code):
                    self.assertNotRegex(text, rf"\b{code}\b")
            self.assertIn("Cần xem xét", text)

    def test_pdf_when_its_libraries_are_there(self):
        why = office.write_pdf([("h1", "Tiêu đề"), ("table", [["Mức"], ["Đạt"]]), ("bullet", "Kỹ năng <b>")], self.out / "x.pdf", "AmberX", labels.tones())
        if why and "not installed" in why:
            self.skipTest(why)
        self.assertIsNone(why)
        import pypdf
        self.assertIn("Kỹ năng <b>", pypdf.PdfReader(self.out / "x.pdf").pages[0].extract_text())

    def test_amounts_stay_numbers_in_excel(self):
        recruiting.add_cost(self.run_dir, "agency", 3_500_000)
        text, made = recruiting.write([self.run_dir], self.out, "r", "REQ")
        self.assertIn("3.500.000 đồng", text)
        from openpyxl import load_workbook
        ws = load_workbook(self.out / "r.xlsx")["Chi phí"]
        self.assertEqual((ws["C2"].value, ws["C2"].number_format), (3_500_000, '#,##0" đồng"'))

    def test_score_stays_inside_its_range_after_a_penalty(self):
        cfg = json.loads(json.dumps(score.CFG))
        f = formula.load("amberx-default")
        f["score_penalty"]["enabled"] = True
        cid = "CAND-004"
        analysis = json.loads((self.run_dir / f"04-ai-analysis/{cid}.json").read_text(encoding="utf-8"))
        cfg["mandatory_rules"][0].update(failure_action="score_penalty", penalty_pct=60, unknown_treatment="treat_as_failed")
        with mock.patch.object(score, "CFG", cfg), mock.patch.object(score, "FORMULA", f):
            prof = {**score.PROFILES[cid], cfg["mandatory_rules"][0]["condition"].get("field", "x"): 0}
            s = score.compute(cid, analysis, prof)
        self.assertEqual(s["mandatory_status"], "failed_penalty")
        self.assertTrue(s["score_range"][0] <= s["overall_score"] <= s["score_range"][1], s["score_range"])

    def test_a_report_without_a_note_does_not_claim_the_data_is_fake(self):
        self.assertNotIn("GIẢ LẬP", score.DEFAULT_REPORT_NOTE)


class CommandLine(unittest.TestCase):
    def test_help_lists_every_command(self):
        out = subprocess.run([sys.executable, "-I", str(SKILL / "scripts/amberx.py"), "--help"], capture_output=True, encoding="utf-8").stdout
        cmds = amberx.parser()._subparsers._group_actions[0].choices
        for name in cmds:
            self.assertRegex(out, rf"(?m)^  {name}\b|also: {name}")


if __name__ == "__main__":
    unittest.main()
