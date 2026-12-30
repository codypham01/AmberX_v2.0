"""Hiring plan, job post, offer terms, costs and the recruiting report. Run: python -m unittest discover -s tests"""
import copy
import datetime as dt
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decisions  # noqa: E402
import jobpost  # noqa: E402
import offer  # noqa: E402
import plan  # noqa: E402
import recruiting  # noqa: E402

TODAY = dt.date(2026, 12, 29)
JD = "# Kế toán tổng hợp\nYêu cầu:\n- Tối thiểu 3 năm kinh nghiệm kế toán\n- Thành thạo Excel\n- Ưu tiên biết SAP\n"
POST = {"lang": "vi", "title": "Kế toán tổng hợp", "hook": "Đội 5 người, báo cáo thẳng cho kế toán trưởng.", "location": "Hà Nội",
        "work_mode": "hybrid", "employment": "full_time", "salary": {"show": True, "min": 20_000_000, "max": 25_000_000, "basis": "gross"},
        "responsibilities": ["Lập báo cáo tài chính tháng"], "must_have": [{"text": "3 năm kinh nghiệm", "jd_quote": "Tối thiểu 3 năm kinh nghiệm kế toán"}],
        "nice_to_have": [{"text": "Biết SAP", "jd_quote": "Ưu tiên biết SAP"}], "benefits": ["Thưởng tháng 13"], "process": ["Gọi 20 phút", "Phỏng vấn"],
        "apply": "tuyendung@congty.vn", "deadline": "2027-01-31"}
TERMS = {**offer.template("CAND-001"), "salary": {"amount": 22_000_000, "basis": "gross"}, "level": "college", "probation_days": 60,
         "probation_pay_pct": 85, "start_date": "2027-02-01", "valid_until": "2027-01-10", "region": "I"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.run_dir = self.make("REQ-1", 6)

    def make(self, req, n, received="2026-11-02"):
        run = self.base / req
        self.put(run, "01-input/identity_vault.json", {f"CAND-{i:03d}": {"full_name": "Nguyễn Minh Khoa", "received_at": received} for i in range(1, n + 1)})
        for i in range(1, n + 1):
            self.put(run, f"02-anonymized/CAND-{i:03d}.privacy_report.json", {})
        self.put(run, "06-output/ranking.json", [{"candidate_id": f"CAND-{i:03d}", "overall_score": 90 - i, "mandatory_status": "passed"} for i in range(1, n + 1)])
        self.put(run, "01-input/jd/jd.md", JD)
        return run

    @staticmethod
    def put(run, rel, data):
        p = run / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def decide(self, cid, decision, on, stage="screening", run=None):
        decisions.record(run or self.run_dir, cid, decision, "Đủ kinh nghiệm", stage, None, "recruiter", None, on)


class Post(Base):
    def blocks(self, **kw):
        p = {**copy.deepcopy(POST), **kw}
        return [m for lv, m in jobpost.check(p, JD, {"min": 18_000_000, "max": 26_000_000, "basis": "gross"}, TODAY) if lv == "block"]

    def test_good_post_passes(self):
        self.assertEqual(self.blocks(), [])

    def test_blocks(self):
        for why, kw in {"no JD line": {"must_have": [{"text": "Có bằng CPA", "jd_quote": "Có bằng CPA"}]},
                        "no quote": {"must_have": ["Có bằng CPA"]},
                        "gender": {"responsibilities": ["Ưu tiên nữ"]}, "age": {"hook": "Dưới 30 tuổi"},
                        "band": {"salary": {"show": True, "min": 20_000_000, "max": 30_000_000, "basis": "gross"}},
                        "millions": {"salary": {"show": True, "min": 20, "max": 25, "basis": "gross"}},
                        "deadline": {"deadline": "2026-12-01"}, "mode": {"work_mode": "x"}, "field": {"score": 1}, "title": {"title": ""},
                        "list": {"benefits": "x"}}.items():
            with self.subTest(why):
                self.assertTrue(self.blocks(**kw))

    def test_files_and_removal_when_blocked(self):
        self.assertEqual(jobpost.run(self.run_dir)[1], [])  # writes the empty content file
        self.put(self.run_dir, "09-outbox/job-post.json", {**POST, "hook": "</script><b>x"})
        found, made = jobpost.run(self.run_dir, "Công ty Thử", TODAY)
        self.assertEqual(len(made), 5)
        out = self.run_dir / "09-outbox" / "job-post"
        for c in jobpost.CHANNELS:
            text = (out / f"{c}.txt").read_text(encoding="utf-8")
            for s in ("Kế toán tổng hợp - Công ty Thử", "20.000.000 đồng - 25.000.000 đồng/tháng (gross)", "tuyendung@congty.vn", "31/01/2027"):
                self.assertIn(s, text)
        page = (out / "careers.html").read_text(encoding="utf-8")
        self.assertNotIn("</script><b>", page)
        ld = json.loads(re.search(r'ld\+json">(.*?)</script>', page, re.S).group(1))
        self.assertEqual((ld["@type"], ld["baseSalary"]["value"]["maxValue"], ld["validThrough"]), ("JobPosting", 25_000_000, "2027-01-31"))
        self.put(self.run_dir, "09-outbox/job-post.json", {**POST, "hook": "Chỉ tuyển nam"})
        jobpost.run(self.run_dir, "", TODAY)
        self.assertEqual(list(out.glob("*")), [])


class Offer(Base):
    def found(self, want="block", **kw):
        return [m for lv, m in offer.check(self.run_dir, {**copy.deepcopy(TERMS), **kw}, TODAY) if lv == want]

    def test_take_home(self):
        p, d = offer.law(), dt.date(2027, 1, 15)
        # by hand: 30m - 3.15m insurance; taxable 11.35m -> 0.5m + 0.135m
        self.assertAlmostEqual(offer.net(30e6, d, "I", 0, p), 26_215_000)
        # by hand: insurance 50.6m x 9.5% + 60m x 1%; taxable 39.093m -> 0.5m + 2m + 1.8186m
        self.assertAlmostEqual(offer.net(60e6, d, "I", 0, p), 50_274_400)
        # by hand, above both caps: 4.807m + 1.14m; taxable 178.553m -> 0.5 + 2 + 6 + 12 + 27.49355m
        self.assertAlmostEqual(offer.net(200e6, d, "I", 0, p), 146_059_450)
        self.assertEqual(offer.net(15e6, d, "I", 0, p), 15e6 * 0.895)
        for g in (12e6, 45e6, 130e6, 400e6):
            for n in (0, 2):
                self.assertAlmostEqual(offer.gross_for(offer.net(g, d, "I", n, p), d, "I", n, p), g, delta=1)

    def test_minimum_wage_follows_the_start_date(self):
        s = {"amount": 5_500_000, "basis": "gross"}
        self.assertTrue(any("tối thiểu vùng" in m for m in self.found(salary=s)))
        self.assertFalse(any("tối thiểu vùng" in m for m in self.found(salary=s, start_date="2026-12-30", valid_until="2026-12-30")))

    def test_blocks(self):
        self.assertEqual(self.found(), [])
        for kw in ({"probation_days": 61}, {"level": "other", "probation_days": 7}, {"probation_pay_pct": 84}, {"probation_days": None},
                   {"contract_months": 0.5}, {"contract_months": 40}, {"valid_until": "2027-03-01"}, {"start_date": "2026-01-01"}, {"level": ""},
                   {"salary": {"amount": 22, "basis": "gross"}}, {"salary": {"amount": 22e6, "basis": ""}}, {"region": "V"},
                   {"bonus": "Gửi Nguyễn Minh Khoa"}, {"bonus": "gọi 0912345678"}, {"allowances": [{"name": "Ăn trưa"}]}, {"dependants": 2}):
            with self.subTest(kw):
                self.assertTrue(self.found(**kw))
        self.assertEqual(self.found(level="manager", probation_days=180), [])
        self.assertEqual(self.found(probation_days=0, probation_pay_pct=None), [])

    def test_band(self):
        plan.update(self.run_dir, low=18_000_000, high=20_000_000)
        self.assertTrue(any("vượt khung" in m for m in self.found()))
        self.assertEqual(self.found(band_exception="Giám đốc duyệt vì kinh nghiệm SAP"), [])

    def test_approval_covers_only_the_exact_terms(self):
        self.assertEqual(offer.run(self.run_dir, "CAND-001"), ([], False, True))
        with self.assertRaises(ValueError):  # an empty form cannot be approved
            offer.run(self.run_dir, "CAND-001", "recruiter", TODAY)
        self.put(self.run_dir, "08-hiring/offer/CAND-001.json", TERMS)
        self.assertFalse(offer.run(self.run_dir, "CAND-001", None, TODAY)[1])
        self.assertTrue(offer.run(self.run_dir, "CAND-001", "recruiter", TODAY)[1])
        self.assertEqual(offer.ready(self.run_dir, "CAND-001", TODAY)["salary"]["amount"], 22_000_000)
        with self.assertRaises(ValueError):  # the deadline has passed since
            offer.ready(self.run_dir, "CAND-001", dt.date(2027, 1, 11))
        p = offer.path(self.run_dir, "CAND-001")
        t = json.loads(p.read_text(encoding="utf-8"))
        p.write_text(json.dumps({**t, "salary": {"amount": 23_000_000, "basis": "gross"}}), encoding="utf-8")
        self.assertFalse(offer.run(self.run_dir, "CAND-001", None, TODAY)[1])
        offer.run(self.run_dir, "CAND-001", "recruiter", TODAY)
        self.assertEqual(len(offer.history(self.run_dir, "CAND-001")), 2)
        text = (self.run_dir / "07-report" / "CAND-001_offer.md").read_text(encoding="utf-8")
        self.assertIn("| 2 |", text)
        self.assertNotIn("Khoa", text)

    def test_no_offer_after_a_rejection(self):
        self.decide("CAND-001", "reject", "2026-11-05")
        with self.assertRaises(ValueError):
            offer.run(self.run_dir, "CAND-001")


class Report(Base):
    def fill(self):
        plan.update(self.run_dir, opened="2026-11-01", target="2026-12-01")
        self.decide("CAND-001", "shortlist", "2026-11-05")
        self.decide("CAND-001", "advance", "2026-11-10", "interview")
        self.decide("CAND-001", "offer", "2026-11-15", "offer")
        self.decide("CAND-001", "accepted", "2026-11-20", "offer")
        self.decide("CAND-002", "shortlist", "2026-11-06")
        self.decide("CAND-002", "offer", "2026-11-12", "offer")
        self.decide("CAND-002", "declined", "2026-11-14", "offer")
        recruiting.set_source(self.run_dir, "linkedin", ["CAND-001", "CAND-003"])
        recruiting.set_source(self.run_dir, "referral", ["CAND-002"])
        recruiting.add_cost(self.run_dir, "job_ad", 3_000_000, channel="linkedin", on="2026-11-01")
        recruiting.add_cost(self.run_dir, "recruiter_time", hours=10, rate=200_000, on="2026-11-03")

    def test_figures(self):
        self.fill()
        d = recruiting.collect([self.run_dir], TODAY)
        self.assertEqual([n for _, n in d["steps"]], [6, 6, 2, 2, 2, 1, 0])
        self.assertEqual((d["external"], d["internal"], d["cph"]), (3_000_000, 2_000_000, 5_000_000))
        self.assertEqual((d["took"], d["answered"]), (1, 2))
        self.assertEqual(d["fill"], {"n": 1, "median": 19, "p90": 19})
        spans = dict(d["spans"])
        self.assertEqual(spans["Time to hire: nhận CV → nhận offer"]["median"], 18)
        self.assertEqual(spans["Nhận CV → shortlist"], {"n": 2, "median": 3.5, "p90": 4})
        self.assertEqual(spans["Phỏng vấn → offer"]["n"], 1)  # CAND-002 has no recorded interview: not guessed
        li = d["channels"]["linkedin"]
        self.assertEqual((li["cvs"], li["shortlisted"], li["accepted"], li["cost"]), (2, 1, 1, 3_000_000))
        self.assertEqual(d["channels"]["unknown"]["cvs"], 3)
        self.assertEqual(d["months"]["2026-11"]["offered"], 2)

    def test_open_requisition_is_not_in_time_to_fill(self):
        self.fill()
        plan.update(self.run_dir, headcount=2)
        d = recruiting.collect([self.run_dir], TODAY)
        self.assertEqual(d["fill"]["n"], 0)
        self.assertEqual((d["reqs"][0]["filled"], d["reqs"][0]["days"], d["reqs"][0]["late"]), (False, 58, True))

    def test_backwards_dates_are_left_out_and_counted(self):
        self.decide("CAND-001", "shortlist", "2026-10-01")
        d = recruiting.collect([self.run_dir], TODAY)
        self.assertEqual((dict(d["spans"])["Nhận CV → shortlist"]["n"], d["bad_dates"]), (0, 1))

    def test_all_runs_and_files(self):
        self.fill()
        self.make("REQ-2", 3)
        runs = sorted(self.base.glob("REQ-*"))
        text, made = recruiting.write(runs, self.base, "recruiting-all", "tất cả", TODAY)
        self.assertEqual(len(made), 3)
        self.assertIn("50% (1/2 offer đã có trả lời) ⚠️ mẫu nhỏ", text)
        self.assertIn("REQ-2", text)
        page = (self.base / "recruiting-all.html").read_text(encoding="utf-8")
        for bad in ("Khoa", "http:", "https:", "<script"):
            self.assertNotIn(bad, page)

    def test_empty_run_does_not_divide_by_zero(self):
        text, _ = recruiting.write([self.make("REQ-3", 0)], self.base, "x", "x", TODAY)
        self.assertIn("chưa ghi chi phí", text)

    def test_costs(self):
        c = recruiting.add_cost(self.run_dir, "agency", 5_000_000)
        recruiting.void_cost(self.run_dir, c["id"])
        self.assertEqual(recruiting.costs(self.run_dir), [])
        self.assertEqual(recruiting.add_cost(self.run_dir, "agency", 1)["id"], 3)  # a cancelled number is never used again
        for kw in ({"amount": -1}, {"amount": float("nan")}, {}, {"hours": 2}, {"amount": 1, "hours": 1, "rate": 1}, {"amount": 1, "on": "2999-01-01"},
                   {"amount": 1, "note": "trả Nguyễn Minh Khoa"}, {"amount": 1, "channel": "x"}):
            with self.subTest(kw), self.assertRaises(ValueError):
                recruiting.add_cost(self.run_dir, "agency", **kw)
        with self.assertRaises(ValueError):
            recruiting.void_cost(self.run_dir, 1)

    def test_plan(self):
        for kw in ({"low": 45, "high": 50}, {"low": 30_000_000}, {"low": 30_000_000, "high": 20_000_000}, {"headcount": 0}, {"opened": "x"},
                   {"opened": "2026-12-01", "target": "2026-11-01"}):
            with self.subTest(kw), self.assertRaises(ValueError):
                plan.update(self.run_dir, **kw)


if __name__ == "__main__":
    unittest.main()
