"""AmberX JD Check (spec 14 §9, rule-based part): advisory checks on the JD before it is posted.

Levels:
  block  wording that discriminates on a protected attribute (Labour Code 2019 Art. 8,
         Decree 145/2020; spec 00 PRO-2). Fix before posting or drafting a job post.
  warn   things that usually cost candidates or clarity: no work mode / location,
         a very long must-have list, criteria the JD never mentions.
  info   useful but optional: salary range.

Rules are wording patterns, not legal advice: a hit is a prompt for a human to look.
The JD is not candidate data, so reading it is fine.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

# "Nam" is also part of place names and other words: "Nam Định", "Nam Á", "nam châm".
NOT_PLACE = r"(?!\s*(?:bộ|định|á|phi|cực|mỹ|châm|sài gòn|từ liêm|trung bộ|quốc|việt)\b)"
# A bare noun in one of these sentences promises equal treatment: "không phân biệt giới tính", "regardless of gender".
EQUAL = re.compile(r"không (?:phân biệt|yêu cầu|giới hạn|quan trọng)|bất kể|regardless of|irrespective of|without regard to|"
                   r"(?:not|never) discriminate|equal[- ]opportunit", re.I)
BARE = re.compile(r"độ tuổi|giới tính|gender|tôn giáo|religion|religious|ethnicity|ethnic|nationality|quê quán|hộ khẩu|ngoại hình|"
                  r"nam\s*/\s*nữ|dân tộc kinh", re.I)

# (category, pattern) - matched case-insensitively on the NFC text.
DISCRIMINATION = [
    ("tuổi / age", r"\b(độ tuổi|do tuoi|tuổi từ|tu(?:ổ|o)i\s*:?\s*\d{2}(?:\s*(?:-|–|đến|den)\s*\d{2})?\b|tối đa \d{2} tuổi|sinh năm (?:19|20)\d\d|dưới \d{2} tuổi|trên \d{2} tuổi|từ \d{2}\s*(?:-|–|đến)\s*\d{2} tuổi|\d{2}\s*(?:-|–)\s*\d{2} tuổi|"
                    r"không quá \d{2} tuổi|age(?:d)? (?:between|under|below|over)|under \d{2} years old|young(?:er)? (?:candidates?|team member)|"
                    r"recent graduates? only|max(?:imum)? age|age limit|aged?\s*:?\s*\d{2})\b"),
    ("giới tính / gender", r"(\b(?:chỉ tuyển|ưu tiên|tuyển|cần|yêu cầu|chi tuyen|uu tien)\s+(?:\d+\s+)?(?:bạn\s+|ứng viên\s+)?(?:nam|nữ|nu)\b" + NOT_PLACE + r"|"
                           r"^\W*(?:nam|nữ)\s*[,:]|\bnữ\s*,?\s*(?:từ|dưới|tuổi|độ tuổi|\d{2}\s*[-–])|^\W*(?:male|female)\s*,|\bgioi tinh\b|\bnam\s*/\s*nữ\b|\bgiới tính\b|\b(male|female)\s+(only|preferred|candidates?)\b|"
                           r"\bgender\b|^\s*(?:[-*•+]|\d+[.)])\s*(?:nam|nữ)\b" + NOT_PLACE + r")"),
    ("ngoại hình / appearance", r"\b(ngoại hình|ngoai hinh|chiều cao|cân nặng|ưa nhìn|dễ nhìn|good[- ]looking|attractive appearance|height\s*[:≥>]|weight\s*[:≤<])"),
    ("hôn nhân, gia đình / marital or family status", r"\b(đã lập gia đình|chưa lập gia đình|độc thân|chưa có con|không có con|married|single only|no children)\b"),
    ("tôn giáo / religion", r"\b(tôn giáo|religion|religious)\b"),
    ("dân tộc / ethnicity", r"\b(dân tộc kinh|người kinh|ethnicity|ethnic)\b"),
    ("quê quán, hộ khẩu / origin", r"\b(hộ khẩu|ho khau|quê quán|người địa phương|native (?:vietnamese|english)|nationality)\b"),
    ("sức khoẻ / health", r"(?<!bảo hiểm )\b(sức khỏe tốt|sức khoẻ tốt|không mắc bệnh|good health|no disabilit)\w*"),
]
WORK_MODE = r"\b(onsite|on-site|remote|hybrid|từ xa|tại văn phòng|làm việc tại|địa điểm làm việc|work location|location)\b"
SALARY = r"(\blương\b|\bsalary\b|thu nhập|\bvnd\b|\busd\b|triệu|\$\s?\d|\bnet\b|\bgross\b|cạnh tranh|competitive)"
REQ_HEAD = r"^\s*(#+\s*)?(yêu cầu|requirements?|qualifications?|must[- ]have|bạn cần có|what you need)\b"
ANY_HEAD = r"^\s*(#+\s+\S|[A-ZĐÀ-Ỹ][A-ZĐÀ-Ỹ /&]{3,}:?\s*$|(quyền lợi|phúc lợi|benefits|nice to have|ưu tiên|mô tả công việc|responsibilities)\b)"
MAX_MUST_HAVES = 10


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return unicodedata.normalize("NFC", "".join(c for c in s if unicodedata.category(c) != "Mn")).replace("đ", "d")


def _line_of(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return text[start:end if end != -1 else len(text)].strip()


def _equal_treatment(text: str, m: re.Match) -> bool:
    start = max(text.rfind(c, 0, m.start()) for c in "\n.;!?") + 1
    return bool(BARE.fullmatch(m.group(0).strip()) and EQUAL.search(text[start:m.start()]))


def must_have_count(text: str) -> int:
    lines, inside, n = text.splitlines(), False, 0
    for ln in lines:
        if re.match(REQ_HEAD, ln, re.I):
            inside = True
            continue
        if inside and re.match(ANY_HEAD, ln, re.I) and not re.match(r"^\s*[-*•+]", ln):
            inside = False
        if inside and re.match(r"^\s*([-*•+]|\d+[.)])\s+\S", ln):
            n += 1
    return n


def _expected_terms(crit: dict) -> list[str]:
    ev = crit.get("expected_value") or {}
    terms = []
    for k in ("skills", "certifications", "industries"):
        terms += [t for t in ev.get(k) or [] if isinstance(t, str)]
    return terms


def _mentioned(term: str, folded_jd: str) -> bool:
    """A term counts as mentioned when it appears as is, or at least half of its words do
    ("Energy/Utilities" is covered by a JD that says "utilities")."""
    t = _fold(term)
    if t in folded_jd:
        return True
    words = re.findall(r"[a-z0-9]{3,}", t)
    return bool(words) and sum(w in folded_jd for w in words) / len(words) >= 0.5


def check(jd_text: str, requisition: dict | None = None) -> list[dict]:
    text = unicodedata.normalize("NFC", jd_text)
    out = []
    for cat, pat in DISCRIMINATION:
        for m in re.finditer(pat, text, re.I | re.M):
            if _equal_treatment(text, m):
                continue
            out.append({"level": "block", "rule": "discriminatory_wording", "category": cat,
                        "match": m.group(0), "line": _line_of(text, m.start())[:200]})
    if not re.search(WORK_MODE, text, re.I):
        out.append({"level": "warn", "rule": "missing_work_mode",
                    "message": "JD chưa nêu hình thức hoặc địa điểm làm việc (onsite / hybrid / remote, thành phố)."})
    n = must_have_count(text)
    if n > MAX_MUST_HAVES:
        out.append({"level": "warn", "rule": "requirement_overload",
                    "message": f"Phần yêu cầu có {n} gạch đầu dòng (> {MAX_MUST_HAVES}). Tách phần bắt buộc và phần ưu tiên."})
    if not re.search(SALARY, text, re.I):
        out.append({"level": "info", "rule": "missing_salary", "message": "JD không có thông tin lương hoặc khoảng lương."})
    if requisition:
        folded = _fold(text)
        for c in requisition.get("criteria") or []:
            missing = [t for t in _expected_terms(c) if not _mentioned(t, folded)]
            if missing:
                out.append({"level": "warn", "rule": "criteria_not_in_jd", "criterion_id": c.get("criterion_id"),
                            "message": f"Tiêu chí '{c.get('name')}' chấm theo {', '.join(missing)} nhưng JD không nhắc tới. "
                                       "Ứng viên không biết để nêu trong CV."})
    return sorted(out, key=lambda f: ("block", "warn", "info").index(f["level"]))


GROUPS = (("block", "Phải sửa trước khi đăng"), ("warn", "Nên xem lại"), ("info", "Gợi ý thêm"))


def render_md(req_id: str, findings: list[dict]) -> str:
    """The verdict first, then the findings, the ones that stop a posting on top."""
    n = {lv: sum(f["level"] == lv for f in findings) for lv, _ in GROUPS}
    verdict = "Chưa nên đăng: có câu chữ dễ bị xem là phân biệt đối xử." if n["block"] else "Có thể soạn tin đăng."
    rows = [f"# Kiểm tra JD - {req_id}", "", f"**{verdict}** {n['block']} phải sửa, {n['warn']} nên xem lại, {n['info']} gợi ý."]
    cell = lambda s: s.replace("|", "/")  # noqa: E731
    for lv, title in GROUPS:
        if not n[lv]:
            continue
        rows += ["", f"## {title}", ""]
        if lv == "block":
            rows += ["| Nhóm | Câu chữ | Trong dòng |", "|---|---|---|"]
            rows += dict.fromkeys(f"| {f['category'].split(' / ')[0].capitalize()} | {cell(f['match'].strip())} | {cell(f['line'])} |"
                                  for f in findings if f["level"] == lv)
            rows += ["", "Bỏ các yêu cầu này, hoặc viết lại thành yêu cầu của công việc."]
        else:
            rows += [f"- {f['message']}" for f in findings if f["level"] == lv]
    rows += ["", "Máy dò theo câu chữ, không phải tư vấn pháp lý, và có thể bỏ sót. Mỗi mục là gợi ý để người xem lại."]
    return "\n".join(rows) + "\n"


def run(run_dir: Path, requisition: dict | None, req_id: str) -> list[dict]:
    jd = run_dir / "01-input" / "jd" / "jd.md"
    findings = check(jd.read_text(encoding="utf-8"), requisition)
    out = run_dir / "07-report" / f"{req_id}_jd-check.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_md(req_id, findings), encoding="utf-8")
    return findings
