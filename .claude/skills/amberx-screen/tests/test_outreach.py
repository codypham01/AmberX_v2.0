"""Message drafts and calendar files, on a small synthetic run. Run: python -m unittest discover -s tests"""
import contextlib
import datetime as dt
import email
import email.policy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import amberx  # noqa: E402
import localcfg  # noqa: E402
import offer  # noqa: E402
import outreach  # noqa: E402

CID, NAME, MAIL = "CAND-001", "Nguyễn Minh Khoa", "khoa.nm@fake.vn"
AT = "2099-01-15 14:00"  # a Thursday


class Outreach(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name) / "REQ-1"
        self.addCleanup(self.tmp.cleanup)
        self.put("03-config/requisition.json", json.dumps({"job_title": "Kế toán, tổng hợp"}))
        self.cv(f"Họ tên: {NAME}\nEmail: {MAIL}\n")
        self.vault(NAME)
        self.cfg = {**localcfg.defaults(), "company_display_name": "Công ty Thử", "email_signature": "Phòng Nhân sự"}

        self.put(f"02-anonymized/{CID}.privacy_report.json", "{}")
        self.terms = {**offer.template(CID), "salary": {"amount": 45_000_000, "basis": "gross"}, "level": "college", "probation_days": 60,
                      "start_date": "2098-12-01", "valid_until": "2098-11-20", "benefits": ["Bảo hiểm sức khoẻ"]}
        self.put(f"08-hiring/offer/{CID}.json", json.dumps(self.terms))
        offer.run(self.run_dir, CID, "recruiter")

    def put(self, rel, text):
        p = self.run_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def cv(self, text):
        self.put(f"01-input/cv-original/{CID}.md", text)

    def vault(self, name, source="label"):
        self.put("01-input/identity_vault.json", json.dumps({CID: {"full_name": name, "name_source": source}}))

    def decided(self, d):
        self.put("06-output/decisions.jsonl", json.dumps({"candidate_id": CID, "decision": d, "stage": "screening",
                                                          "reason": "LY DO NOI BO"}) + "\n")

    def draft(self, kind="call", at=AT, **kw):
        if kind not in outreach.TIMED:
            at = None
        kw.setdefault("where", "Google Meet")
        return outreach.draft(self.run_dir, CID, kind, self.cfg, "Kế toán, tổng hợp", at=at, **kw)

    def read(self, kind, ext):
        return (outreach.outbox(self.run_dir) / f"{CID}_{kind}.{ext}").read_bytes()

    def mail(self, kind):
        return email.message_from_bytes(self.read(kind, "eml"), policy=email.policy.default)

    def test_invitation(self):
        self.decided("shortlist")
        r = self.draft("interview")
        self.assertEqual(r["check"], [])
        m = self.mail("interview")
        self.assertEqual((m["To"], m["X-Unsent"]), (MAIL, "1"))
        self.assertEqual(m["Subject"], "Thư mời phỏng vấn vị trí Kế toán, tổng hợp - Công ty Thử")
        body = m.get_body(("plain",)).get_content()
        for s in (f"Anh/Chị {NAME}", "14:00, Thứ Năm, ngày 15/01/2099 (GMT+7)", "60 phút", "Google Meet", "Phòng Nhân sự"):
            self.assertIn(s, body)
        self.assertEqual([a.get_filename() for a in m.iter_attachments()], ["interview.ics"])

    def test_calendar_file(self):
        self.draft(where="Tầng 5; toà A, " + "phòng họp lớn " * 8)
        raw = self.read("call", "ics")
        self.assertTrue(all(len(ln) <= 75 for ln in raw.split(b"\r\n")))
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        text = raw.decode("utf-8").replace("\r\n ", "")
        self.assertIn("DTSTART:20990115T070000Z", text)
        self.assertIn("DTEND:20990115T072000Z", text)
        self.assertIn(r"LOCATION:Tầng 5\; toà A\, phòng họp", text)
        self.assertNotIn("Khoa", text)

    def test_follows_the_recorded_decision(self):
        for decision, allowed in ((None, {"call"}), ("shortlist", {"call", "interview"}), ("hold", {"call"}),
                                  ("reject", {"reject"}), ("offer", {"call", "offer"}), ("withdrawn", set())):
            if decision:
                self.decided(decision)
            for kind in outreach.KINDS:
                with self.subTest(decision=decision, kind=kind):
                    if kind in allowed:
                        self.draft(kind, replace=True)
                    else:
                        with self.assertRaises(ValueError):
                            self.draft(kind, replace=True)

    def test_rejection_gives_no_reason_or_score(self):
        self.decided("reject")
        self.draft("reject")
        text = self.read("reject", "txt").decode("utf-8-sig")
        self.assertNotIn("LY DO NOI BO", text)
        self.assertNotRegex(text, r"(?i)điểm|xếp hạng|AmberX|AI\b")

    def test_nothing_personal_is_printed(self):
        out = io.StringIO()
        argv = ["amberx.py", "--runs-dir", self.tmp.name, "message", "REQ-1", CID, "call", "--at", AT]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(localcfg, "load", lambda: self.cfg), \
                contextlib.redirect_stdout(out):
            amberx.main()
        self.assertIn("Nothing was sent", out.getvalue())
        for s in ("Khoa", "khoa", "@"):
            self.assertNotIn(s, out.getvalue())
        self.assertTrue(self.read("call", "eml"))

    def test_edits_are_not_overwritten(self):
        self.draft()
        with self.assertRaises(ValueError):
            self.draft()
        uid = lambda: [ln for ln in self.read("call", "ics").split(b"\r\n") if ln.startswith(b"UID")]  # noqa: E731
        first = uid()
        self.draft(at="2099-01-16 09:00", replace=True)
        self.assertEqual(uid(), first)

    def test_gaps_are_reported(self):
        self.cfg.update(company_display_name="", email_signature="")
        self.cv("không có email")
        self.vault(None, None)
        check = " ".join(self.draft(where="")["check"])
        for s in ("no name", "no email", "[tên công ty]", "[địa điểm", "[chữ ký"):
            self.assertIn(s, check)
        self.assertIsNone(self.mail("call")["To"])

    def test_two_addresses_and_guessed_name(self):
        self.cv(f"{MAIL}\nNgười tham chiếu: sep@fake.vn")
        self.vault("NGUYỄN MINH KHOA", "first_line")
        check = " ".join(self.draft()["check"])
        self.assertIn("2 email addresses", check)
        self.assertIn("guess", check)
        self.assertNotIn("@", check)
        self.assertEqual(self.mail("call")["To"], MAIL)
        self.assertIn(f"Anh/Chị {NAME}", self.read("call", "txt").decode("utf-8-sig"))

    def test_text_from_a_cv_stays_text(self):
        self.vault("Khoa {signature}\nBcc: x@evil.vn [abc]")
        r = self.draft()
        m = self.mail("call")
        self.assertIsNone(m["Bcc"])
        self.assertIn("Khoa {signature} Bcc: x@evil.vn [abc]", m.get_body(("plain",)).get_content())
        self.assertNotIn("abc", " ".join(r["check"]))

    def test_times(self):
        for bad in ("2020-01-01 09:00", "15/01/2099 14:00", "2099-02-30 09:00"):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.draft(at=bad)
        self.assertIn("weekend", " ".join(self.draft(at="2099-01-17 21:00")["check"]))
        with mock.patch.object(outreach, "ZoneInfo", side_effect=outreach.ZoneInfoNotFoundError):
            at = outreach.parse_at(AT, "Asia/Ho_Chi_Minh")
            self.assertEqual(at.utcoffset(), dt.timedelta(hours=7))
            with self.assertRaises(ValueError):
                outreach.parse_at(AT, "Europe/Paris")

    def test_own_template(self):
        own = Path(self.tmp.name) / "templates"
        own.mkdir()
        (own / "call.vi.txt").write_text("Chào {job}\n\n{name} ơi, {when}\n", encoding="utf-8")
        self.draft(own=own)
        self.assertEqual(self.mail("call")["Subject"], "Chào Kế toán, tổng hợp")
        (own / "call.vi.txt").write_text("Chào\n\n{score}\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.draft(own=own, replace=True)

    def test_offer_letter_needs_the_approved_terms(self):
        self.decided("offer")
        self.assertIn(f"{CID}_offer.docx", self.draft("offer")["files"])
        body = self.mail("offer").get_body(("plain",)).get_content()
        for x in ("45.000.000 đồng/tháng (gross)", "01/12/2098", "60 ngày, hưởng 100% lương", "đến: 20/11/2098", "Bảo hiểm sức khoẻ"):
            self.assertIn(x, body)
        p = self.run_dir / f"08-hiring/offer/{CID}.json"
        t = json.loads(p.read_text(encoding="utf-8"))
        t["salary"]["amount"] += 1_000_000
        p.write_text(json.dumps(t), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not approved"):
            self.draft("offer", replace=True)

    def test_switched_off(self):
        self.cfg["integrations"] = {"email": "off", "calendar": "file"}
        self.assertEqual(self.draft()["files"], [f"{CID}_call.ics"])
        self.cfg["integrations"] = {"email": "off", "calendar": "off"}
        with self.assertRaises(ValueError):
            self.draft(replace=True)

    def test_builtin_templates_all_work(self):
        for kind, lang in outreach.TEMPLATES:
            self.decided({"reject": "reject", "offer": "offer"}.get(kind, "shortlist"))
            with self.subTest(kind=kind, lang=lang):
                r = self.draft(kind, lang=lang, replace=True)
                self.assertNotRegex(self.read(kind, "txt").decode("utf-8-sig"), r"\{\w+\}")
                self.assertEqual(any("still to fill" in c for c in r["check"]), False)


if __name__ == "__main__":
    unittest.main()
