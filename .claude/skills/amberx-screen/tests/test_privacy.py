"""Masking and Privacy Gate on invented data. Run: python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import anonymize as an  # noqa: E402

NAME = "Nguyễn Minh Khoa"


def body(text, name=NAME):
    return an.anonymize("CAND-001", text, name)[0]


class Masked(unittest.TestCase):
    def gone(self, text, *secrets):
        out = body(text)
        for s in secrets:
            self.assertNotIn(s.lower(), out.lower(), f"{text!r} -> {out!r}")
        self.assertEqual(an.privacy_gate(out, NAME), [], out)

    def test_phone_groupings(self):
        for p in ("0912 34 56 78", "0912.345.678", "0912-345-678", "0912345678", "+84 912 345 678", "(+84) 912 345 678",
                  "+84 (0) 912 345 678", "84912345678", "028 3823 4567", "(028) 3823 4567", "+65 8123 4567",
                  "+1 415 555 0100", "09 12 34 56 78"):
            with self.subTest(p):
                self.gone(f"Kinh nghiệm\nLiên hệ {p} nhé", p)
                self.gone(f"Mobile | {p} | HCM", p)

    def test_family_details_leave_nothing_behind(self):
        for t, s in (("Đã có gia đình, 2 bé", "2 bé"), ("Đã kết hôn và có hai con", "hai con"), ("Married with two kids", "kids"),
                     ("Mother of two", "two"), ("- Nghỉ thai sản 2021, quay lại dự án", "thai sản"), ("- On maternity leave in 2021", "maternity")):
            with self.subTest(t):
                self.gone(f"Kinh nghiệm\n{t}", s)

    def test_short_name_needs_capitals(self):
        self.gone("Kinh nghiệm\n- Nguyễn Khoa là đầu mối; NGUYEN KHOA ký", "Nguyễn Khoa", "NGUYEN KHOA")
        self.assertIn("do long", body("Experience\n- Able to do long shifts", "Đỗ Văn Long"))

    def test_email_written_out(self):
        self.gone("lh khoa.fake (at) example.com", "khoa.fake", "example.com")
        self.gone("lh khoa.fake[at]example[dot]com", "khoa.fake")

    def test_birth_and_age_without_label(self):
        for t, s in (("Sinh năm 1990, tốt nghiệp", "1990"), ("sinh nam 1990", "1990"), ("Ngày sinh | 02/05/1990", "1990"),
                     ("Tôi sinh ngày 2 tháng 5 năm 1990", "1990"), ("Born in 1990", "1990"), ("DOB 02-05-1990", "1990"),
                     ("Nam, 34 tuổi", "34"), ("34 years old", "34"), ("Age 34", "34"), ("Khoa - 02/05/1990", "1990")):
            with self.subTest(t):
                self.gone(t, s)

    def test_protected_attributes_without_label(self):
        for t, s in (("Nam, 34 tuổi", "nam"), ("Email: a@b.vn | Giới tính: Nữ", "nữ"), ("Đã kết hôn, có 2 con", "kết hôn"),
                     ("Độc thân", "độc thân"), ("Kinh nghiệm\nMình chưa lập gia đình", "lập gia đình"),
                     ("Dân tộc Kinh, tôn giáo: không", "kinh"), ("Quê quán Nam Định", "nam định"),
                     ("Quốc tịch VN | Nữ | HCM", "nữ")):
            with self.subTest(t):
                self.gone(t, s)

    def test_address(self):
        for t in ("Địa chỉ 12 Nguyễn Trãi, Phường 7, Quận 5, TP.HCM", "Địa chỉ: 12 Nguyễn Trãi, Phường 7, Quận 5, TP.HCM",
                  "12 Nguyễn Trãi, Phường 7, Quận 5, TP.HCM | Hà Nội", "Địa chỉ | 12 Nguyễn Trãi, Phường 7, Quận 5, TP.HCM, Việt Nam",
                  "Address: 12 Nguyen Trai, Ward 7, District 5"):
            with self.subTest(t):
                self.gone(t, "trãi", "trai", "phường 7", "ward 7", "quận 5", "district 5")
        self.assertIn("TP.HCM", body("Địa chỉ: 12 Nguyễn Trãi, Phường 7, Quận 5, TP.HCM"))
        self.assertNotIn("An Phú", body("Địa chỉ: 12 Đường 7, Phường An Phú, TP.HCM"))

    def test_ids_and_handles(self):
        self.gone("CCCD 079090001234", "079090001234")
        self.gone("Zalo: khoanm.fake", "khoanm")

    def test_missed_by_first_version(self):
        for t, s in (("Call me: 0987/654/321", "654"), ("sdt không chín tám bảy 654 321", "654 321"), ("mail khoa.x@@fake.vn", "khoa.x"),
                     ("Email: khoa.x @ fake.vn", "khoa.x"), ("32t, nam", "32t"), ("Thế hệ 9x, sinh 1992", "1992"),
                     ("Nam - 1992 - Hà Nội", "1992"), ("Có vợ và 2 con", "vợ"), ("Bố của hai bé", "hai bé"), ("Status: Single", "single"),
                     ("Căn hộ B12.05 Vinhomes Central Park, Bình Thạnh", "b12.05"), ("MST cá nhân: 8123456789", "8123456789"),
                     ("Quê: Nghệ An", "nghệ an"), ("Mr Khoa", "khoa"), ("Mình là Khoa", "khoa"), ("fb: khoanm.fake", "khoanm")):
            with self.subTest(t):
                self.gone(t, s)

    def test_personal_block_is_default_deny(self):
        """Labels nobody listed are redacted too, because only work labels are allowed through."""
        for t, s in (("Phái: Nam", "nam"), ("Thường trú: 8 Lạch Tray, Hải Phòng", "lạch tray"), ("Gmail: khoanm.fake", "khoanm"),
                     ("Nhóm máu: O", "o"), ("Tín ngưỡng: Phật tử", "phật tử"), ("Sex - M", "- m"), ("Family: wife and kids", "wife")):
            with self.subTest(t):
                out = body("HỒ SƠ\n" + t).split("\n")[1]
                self.assertTrue(out.endswith(": [REDACTED]"), out)

    def test_initials(self):
        for t in ("N.M. Khoa", "Nguyen M. Khoa", "M.Khoa - Leader", "Khoa N. phụ trách"):
            with self.subTest(t):
                self.gone("Kinh nghiệm\n" + t, "khoa")

    def test_name_forms(self):
        for t in ("NGUYEN MINH KHOA", "Khoa Nguyễn", "Nguyễn  Minh\tKhoa", "Minh Khoa phụ trách", "github: nguyenminhkhoa",
                  "CV_NguyenMinhKhoa_2025", "Mr. Khoa Nguyen"):
            with self.subTest(t):
                self.gone("Kinh nghiệm\n" + t, "khoa")

    def test_table_name_label_does_not_swallow_name(self):
        out, _, name, src = an.anonymize("CAND-001", "Họ tên | Trần Văn An | Nam\nKinh nghiệm\nAn Trần làm SAP", None)
        self.assertEqual((name, src), ("Trần Văn An", "label"))
        self.assertNotIn("Trần", out)


class Kept(unittest.TestCase):
    """Work evidence must survive: an over-masked CV is scored wrongly."""

    def test_work_content_untouched(self):
        for t in ("Senior Consultant, 01/2021 - nay", "03.2019 - 2021 SAP PM", "09-2019 - 12-2020", "2012 - 2017 2018",
                  "Quản lý 40,000 thiết bị, ngân sách 12.000.000.000 VND", "Tăng doanh thu 20-35% trong 3 năm",
                  "Giám sát miền Nam, Việt Nam", "Khách hàng 18-35 tuổi", "Single sign-on, OAuth 2.0",
                  "Dự án tại Quận 7 cho khách hàng", "Đội 12 người, 5 năm kinh nghiệm", "Sinh viên năm 2012",
                  "Thực phẩm Nam Dương, Nam Long Group", "Cho con bú: sản phẩm Vinamilk", "JLPT N2, IELTS 7.0",
                  "Married data sources with SQL", "Tuyển sinh 2005", "03/2019 - 2021 SAP", "05/2019 - 8/2021", "Khoa Cơ khí", "Khoa Nội",
                  "Hỗ trợ anh chị em trong nhóm", "GitHub: quản lý repo", "Status: Completed", "Năm một, năm hai", "Lô 12 tấn hàng"):
            with self.subTest(t):
                self.assertEqual(body("Kinh nghiệm\n" + t), "Kinh nghiệm\n" + t + "\n")

    def test_work_fields_in_personal_block_kept(self):
        for t in ("Vị trí ứng tuyển: SAP Consultant", "Chuyên môn: SAP PM, SAP EAM", "Kinh nghiệm: 7 năm", "Công cụ: Power BI",
                  "Tiếng Anh: IELTS 7.0", "Senior Consultant - Team Lead", "HR Manager | Recruiter", "Sẵn sàng đi làm: 30 ngày",
                  "SAP Consultant với 7 năm kinh nghiệm: triển khai 3 dự án S/4HANA trọn vòng đời cho khách hàng sản xuất"):
            with self.subTest(t):
                self.assertIn(t, body("HỒ SƠ\n" + t))

    def test_unlabelled_section_heads_end_the_block(self):
        self.assertIn("Khách hàng: nhà máy thép", body("HỒ SƠ\nKhoa\nKINH NGHIEM\nKhách hàng: nhà máy thép"))

    def test_work_facts_stay(self):
        for t in ("SAP note 0002345678 applied", "Xử lý chế độ thai sản cho 300 nhân viên", "Built the maternity leave policy", "Married data sources with SQL"):
            with self.subTest(t):
                self.assertIn(t, body(f"Kinh nghiệm\n- {t}"))

    def test_header_place_not_gender(self):
        self.assertIn("Việt Nam", body("Hà Nội, Việt Nam"))
        self.assertIn("Miền Nam", body("Quản lý, Miền Nam"))


class Gate(unittest.TestCase):
    def test_unknown_name_blocks(self):
        self.assertIn("full_name_unverified", an.privacy_gate("x", None))

    def test_residual_blocks(self):
        self.assertIn("phone", an.privacy_gate("gọi 0912 34 56 78", NAME))
        self.assertIn("full_name", an.privacy_gate("Khoa Nguyen", NAME))

    def test_lines_to_check_has_no_text(self):
        got = an.lines_to_check("ok\nmã 1234 5678 901\n2012 - 2017 2018")
        self.assertEqual(got, [{"category": "phone_or_id", "line": 2}])


if __name__ == "__main__":
    unittest.main()
