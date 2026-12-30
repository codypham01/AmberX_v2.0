"""Files as people really save them: Word text boxes and layout tables, Notepad and Excel encodings, the same CV twice,
a wrong name in candidates.csv, a broken JSON file. Run: python -m unittest discover -s tests"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import amberx  # noqa: E402
import anonymize  # noqa: E402
import files  # noqa: E402
import ingest  # noqa: E402
import jdcheck  # noqa: E402

PILOT = SKILL.parents[2] / "07-Pilot-Test-Run"
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:v="urn:v" xmlns:wps="urn:wps"')


def docx(body: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{body}</w:body></w:document>")
    return b.getvalue()


def p(*texts):
    return "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in texts)


def row(*cells):
    return "<w:tr>" + "".join(f"<w:tc>{c}</w:tc>" for c in cells) + "</w:tr>"


class Intake(unittest.TestCase):
    def test_text_box_is_read_once_line_by_line(self):
        box = p("Tran Van An", "0901234567", "SAP FICO")
        body = (f"<w:p><w:r><mc:AlternateContent><mc:Choice><wps:txbx><w:txbxContent>{box}</w:txbxContent></wps:txbx></mc:Choice>"
                f"<mc:Fallback><v:textbox><w:txbxContent>{box}</w:txbxContent></v:textbox></mc:Fallback></mc:AlternateContent></w:r></w:p>")
        self.assertEqual(ingest.docx_text(docx(body + p("Kinh nghiem"))), "Tran Van An\n0901234567\nSAP FICO\nKinh nghiem")

    def test_tables(self):
        t = lambda *rows: "<w:tbl>" + "".join(rows) + "</w:tbl>"  # noqa: E731
        head = p("Quá trình làm việc")
        read = lambda body: ingest.docx_text(docx(body)).split("\n")  # noqa: E731
        self.assertEqual(read(head + t(row(p("2019-2022"), p("FPT", "SAP FICO")))), ["Quá trình làm việc", "2019-2022 | FPT SAP FICO"])
        self.assertEqual(read(head + t(row(p("A") + t(row(p("B1"), p("B2"))), p("C")))), ["Quá trình làm việc", "A B1 | B2 | C"])  # nested: once
        self.assertEqual(read(head + t(row(p("a", "b", "c", "d"), p("e")))), ["Quá trình làm việc", "a", "b", "c", "d", "e"])  # page layout
        self.assertEqual(read(t(row(p("Tran Van An", "0901234567"), p("SAP")))), ["Tran Van An", "0901234567", "SAP"])  # letterhead
        self.assertEqual(read(head + t(f"<w:tr><w:sdt><w:sdtContent><w:tc>{p('X')}</w:tc></w:sdtContent></w:sdt><w:tc>{p('Y')}</w:tc></w:tr>"))[1], "X | Y")

    def test_encodings(self):
        text = "Họ tên: Trần Văn An\nKỹ năng: SAP FICO"
        for enc in ("utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"):
            with self.subTest(enc):
                self.assertEqual(ingest.clean(files.decode(text.encode(enc))), text + "\n")
        self.assertEqual(ingest.clean(files.decode("Đa\u0323i ho\u0323c Quô\u0301c gia".encode("cp1258"))), "Đại học Quốc gia\n")
        self.assertEqual(files.decode("café".encode("cp1252")), "café")
        self.assertEqual(files.decode(b""), "")

    def test_a_wrong_name_in_the_csv_does_not_leave_the_real_one(self):
        for cv, source in (("Họ tên: Trần Văn An\nSAP FICO\n", "label"), ("Trần Văn An\nSAP FICO\n", "first_line")):
            body, _, name, got = anonymize.anonymize("CAND-001", cv, "Tr?n V?n An")
            self.assertEqual((name, got), ("Trần Văn An", source))
            self.assertNotIn("Trần", body)
        self.assertEqual(anonymize.anonymize("CAND-001", "CV\nSAP FICO\n", "Trần Văn An")[3], "csv_not_in_cv")
        self.assertEqual(anonymize.anonymize("CAND-001", "Tran Van An\nSAP FICO\n", "Trần Văn An")[3], "csv")

    def cli(self, base, *a):
        out = io.StringIO()
        args = amberx.parser().parse_args(["--runs-dir", str(base), *a])
        with contextlib.redirect_stdout(out):
            args.run(args)
        return out.getvalue()

    def test_same_cv_twice_and_name_check_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.cli(tmp, "init", "REQ-1")
            raw = Path(tmp) / "REQ-1/01-input/cv-raw"
            cv = "Họ tên: Trần Văn An\nKinh nghiệm\nTư vấn SAP FICO tại FPT, 5 năm\n"
            (raw / "a.txt").write_text(cv, encoding="utf-8")
            (raw / "b.txt").write_text(cv, encoding="utf-16")
            (raw / "c.txt").write_text("CV\nKinh nghiệm\nTư vấn SAP MM\n", encoding="utf-8")
            (raw.parent / "candidates.csv").write_text("file,full_name\nc.txt,Lê Thị Bình\n", encoding="utf-8")
            out = self.cli(tmp, "prepare", "REQ-1")
            self.assertIn("CAND-002: CHECK - same text as CAND-001", out)
            self.assertIn("CAND-003: CHECK - the name in candidates.csv is not in this CV", out)
            self.assertNotIn("Trần", out + (Path(tmp) / "REQ-1/02-anonymized/CAND-002.ai_cv.md").read_text(encoding="utf-8"))

    def test_notepad_call_sheet_and_broken_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "REQ-1"
            shutil.copytree(PILOT, d)
            self.cli(tmp, "calls", "REQ-1")
            f = sorted((d / "01-input/calls").glob("CAND-*.md"))[0]
            f.write_text(f.read_text(encoding="utf-8").replace("Trả lời: ", "Trả lời: có 5 năm", 1), encoding="utf-16")
            self.cli(tmp, "calls", "REQ-1")
            self.assertIn("có 5 năm", (d / "02-anonymized/calls" / f.name).read_text(encoding="utf-8"))
            cfg = d / "03-config/requisition.json"
            req = json.loads(cfg.read_text(encoding="utf-8"))
            req["approval"] = {**(req.get("approval") or {}), "approved_by": "recruiter", "approved_at": "2026-12-30"}
            cfg.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8-sig")
            self.cli(tmp, "score", "REQ-1")
            cfg.write_text("{bad", encoding="utf-8")
            for cmd in ("jdcheck", "score", "status", "kit"):
                with self.subTest(cmd), self.assertRaises(SystemExit) as e:
                    self.cli(tmp, cmd, "REQ-1")
                self.assertIn("requisition.json", str(e.exception))

    def test_jd_report_puts_the_verdict_and_the_worst_first(self):
        found = jdcheck.check("Tuyển kế toán\nTuổi: 22 - 35 | nữ dưới 30\n")
        md = jdcheck.render_md("REQ-1", found)
        self.assertEqual(found[0]["level"], "block")
        self.assertLess(md.index("Chưa nên đăng"), md.index("Phải sửa"))
        self.assertLess(md.index("Phải sửa"), md.index("Nên xem lại"))
        self.assertIn("| Tuổi | Tuổi: 22 - 35 | Tuổi: 22 - 35 / nữ dưới 30 |", md)
        self.assertNotIn("Chưa nên", jdcheck.render_md("REQ-1", []))

    def test_jd_wording(self):
        hits = lambda t: [f["match"] for f in jdcheck.check(t) if f["level"] == "block"]  # noqa: E731
        for fine in ("Không phân biệt giới tính, tôn giáo", "All applicants regardless of gender, religion or nationality", "- Nam Định, Hà Nội",
                     "Bảo hiểm sức khỏe tốt", "Khu vực phía Nam, Việt Nam từ 2019", "Công ty 25 năm tuổi", "Hỗ trợ nhân viên nữ nuôi con nhỏ",
                     "Không yêu cầu độ tuổi", "Tuyển Nam Á và Nam Mỹ"):
            with self.subTest(fine):
                self.assertEqual(hits(fine), [])
        for bad in ("Tuổi: 22 - 35", "Do tuoi 25-30", "Sinh năm 1995 - 2000", "Tuyển 2 nữ lễ tân", "Yêu cầu nữ", "Nữ dưới 30", "Nam, 25-35", "Female, age 22-30",
                    "Tối đa 35 tuổi", "Max age 35", "Uu tien nam", "Không phân biệt vùng miền. Giới tính: Nam", "Không phân biệt tôn giáo, chỉ tuyển nam",
                    "- Nam", "Giới tính: Nữ"):
            with self.subTest(bad):
                self.assertTrue(hits(bad))


if __name__ == "__main__":
    unittest.main()
