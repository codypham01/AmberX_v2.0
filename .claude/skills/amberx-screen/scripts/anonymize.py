"""AmberX - Step 1: anonymise CVs + Privacy Gate (spec 06).

Reads  01-input/cv-original/*.md
Writes 02-anonymized/<id>.ai_cv.md            (the only copy Claude may read)
       02-anonymized/<id>.privacy_report.json (PII categories + counts, never values)
       01-input/identity_vault.json           (candidate_id <-> identity, outside the AI flow)

Name sources, in order: 01-input/candidates.csv (file,full_name), a name label
("Họ tên:", "Full name:"...), then the first line if it looks like a name.
If no name can be established, the gate blocks the CV: an unmasked name cannot
be ruled out.

After masking the gate re-scans; any residual PII blocks the CV (no ai_cv is
written). Logs print candidate_id and categories only, never values.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+84|\+65|\b0)[\s.\-]?\d{2,3}(?:[\s.\-]?\d{3}){2}\b|(?:\+84|\b0)\d{9}\b")
URL = re.compile(r"https?://\S+|\b(?:www\.)?(?:linkedin\.com|facebook\.com|fb\.com|github\.com|zalo\.me|t\.me)/\S+", re.I)
GOV_ID = re.compile(r"\b\d{12}\b|\b\d{9}\b|\b[A-Z]\d{7}\b")  # CCCD (12), CMND (9), passport

NAME_LABEL = re.compile(r"^\s*(?:Họ tên|Họ và tên|Tên|Full name|Name)\s*:\s*(.+?)\s*$", re.I)


def _lbl(*words):
    return re.compile(r"^\s*(?:[-*•]\s*)?(?:" + "|".join(words) + r")\s*:", re.I)


# (category, label regex, replacement); a matching line is replaced whole.
LINE_RULES = [
    ("photo", re.compile(r"^\s*\[(?:Ảnh chân dung|Photo|Ảnh)\]\s*$", re.I), lambda line: "[PHOTO REMOVED]"),
    ("date_of_birth", _lbl("Ngày sinh", "Năm sinh", "Sinh ngày", "Date of birth", "DOB", "Birthday", "Born"), lambda line: "Ngày sinh: [REDACTED]"),
    ("date_of_birth", _lbl("Tuổi", "Age"), lambda line: "[AGE REDACTED]"),
    ("protected_attribute", _lbl("Giới tính", "Gender", "Sex"), lambda line: "[REDACTED]"),
    ("marital_status", _lbl("Tình trạng hôn nhân", "Hôn nhân", "Marital status"), lambda line: "Tình trạng hôn nhân: [REDACTED]"),
    ("religion", _lbl("Tôn giáo", "Religion"), lambda line: "Tôn giáo: [REDACTED]"),
    ("protected_attribute", _lbl("Dân tộc", "Ethnicity", "Race"), lambda line: "[REDACTED]"),
    ("protected_attribute", _lbl("Sức khỏe", "Sức khoẻ", "Health", "Chiều cao", "Cân nặng", "Height", "Weight"), lambda line: "[REDACTED]"),
    ("place_of_origin", _lbl("Quê quán", "Nguyên quán", "Hộ khẩu(?: thường trú)?", "Nơi sinh", "Place of birth", "Hometown"), lambda line: "[REDACTED]"),
    ("government_id", _lbl("CMND", "CCCD", "CMND/CCCD", "Số CCCD", "Passport(?: No\\.?)?", "Hộ chiếu", "ID number", "MST", "Tax code"), lambda line: "[ID REDACTED]"),
    ("signature", _lbl("Signed", "Signature", "Ký tên", "Người ký", "Chữ ký"), lambda line: "[SIGNATURE REMOVED]"),
    ("exact_address", _lbl("Địa chỉ", "Address", "Chỗ ở hiện tại", "Current address"),
     lambda line: generalize_address(line)),
]


def generalize_address(line: str) -> str:
    """Keep city + country only (spec 06 #3). Too few parts to tell them apart -> redact."""
    parts = [p.strip() for p in line.split(":", 1)[1].split(",") if p.strip()]
    if len(parts) < 3:
        return "Địa điểm: [REDACTED]"
    return "Địa điểm: " + ", ".join(parts[-2:])

EDU_HEAD = re.compile(r"^\s*#*\s*(?:Học vấn|Trình độ học vấn|Education|Academic background)\s*:?\s*$", re.I)
REF_HEAD = re.compile(r"^\s*#*\s*(?:Người tham chiếu|Tham chiếu|References?|Referees?)\s*:?\s*$", re.I)
KNOWN_HEADS = (r"Kinh nghiệm(?: làm việc)?|Quá trình công tác|(?:Work |Professional )?Experience|Employment(?: history)?|"
               r"Kỹ năng(?: khác| chuyên môn)?|(?:Technical |Other )?Skills|Chứng chỉ|Certifications?|Ngoại ngữ|Languages?|"
               r"Dự án|Projects?|Tóm tắt|(?:Professional )?Summary|Profile|Mục tiêu(?: nghề nghiệp)?|(?:Career )?Objective|"
               r"Hoạt động|Activities|Sở thích|Interests|Hobbies|Giải thưởng|Awards?|Thành tích|Achievements?|"
               r"Thông tin cá nhân|Personal (?:information|details)|Đào tạo|Training|Courses?|Khoá học|Khóa học")
_MD_OR_CAPS_HEAD = re.compile(r"^\s*(?:#{1,6}\s+\S|[A-ZÀ-Ỹ][A-ZÀ-Ỹ /&]{2,40}:?\s*$)")  # case-sensitive on purpose
_KNOWN_HEAD = re.compile(r"^\s*#*\s*(?:" + KNOWN_HEADS + r")\s*:?\s*$", re.I)


class _AnyHead:
    @staticmethod
    def match(line):
        return _MD_OR_CAPS_HEAD.match(line) or _KNOWN_HEAD.match(line)


ANY_HEAD = _AnyHead
EDU_MAX_LINES = 8  # safety: an education block rarely runs longer; never mask work dates by accident
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def strip_accents(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def name_variants(name: str) -> list[str]:
    toks = name.split()
    vs = {name}
    if len(toks) >= 2:
        vs.add(" ".join([toks[-1]] + toks[:-1]))      # Khoa Nguyễn Minh
        vs.add(" ".join([toks[-1], toks[0]]))         # Khoa Nguyễn
        vs.add(" ".join(toks[1:] + [toks[0]]))        # Minh Khoa Nguyễn
    vs |= {strip_accents(v) for v in list(vs)}
    return sorted(vs, key=len, reverse=True)          # longest first


NOT_A_NAME = re.compile(r"\b(?:cv|curriculum|vitae|resume|résumé|sơ yếu|lý lịch|hồ sơ|ứng viên|ứng tuyển|"
                        r"thông tin|profile|candidate|application|consultant|engineer|manager|developer|"
                        r"chuyên viên|kỹ sư|nhân viên|trưởng|senior|junior|sap)\b", re.I)


def looks_like_name(line: str) -> bool:
    t = line.strip().strip("#").strip()
    toks = t.split()
    return (2 <= len(toks) <= 5 and not re.search(r"[\d@:/|()\[\],.]", t)
            and not NOT_A_NAME.search(t) and not _KNOWN_HEAD.match(t)
            and all(w[0].isupper() for w in toks if w[0].isalpha()))


def load_csv_names(run: Path, vault: dict) -> dict:
    p = run / "01-input" / "candidates.csv"
    if not p.exists():
        return {}
    by_src = {v.get("source_file"): k for k, v in vault.items()}
    # Files inside a sub-folder or a ZIP are stored as "sub/x.pdf" or "a.zip::x.pdf";
    # the csv may give just "x.pdf", which is accepted when that base name is unique.
    base: dict[str, list] = {}
    for src, k in by_src.items():
        if src:
            base.setdefault(re.split(r"::|/", src)[-1], []).append(k)
    out = {}
    with p.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row.get("file") or "").strip().replace("\\", "/")
            cid = by_src.get(key) or (base[key][0] if len(base.get(key, [])) == 1 else None)
            if cid and (row.get("full_name") or "").strip():
                out[cid] = row["full_name"].strip()
    return out


def anonymize(cand_id: str, text: str, known_name: str | None = None, mask_grad_year: bool = True):
    counts: dict[str, int] = {}

    def bump(cat, n=1):
        counts[cat] = counts.get(cat, 0) + n

    text = unicodedata.normalize("NFC", text)
    known_name = unicodedata.normalize("NFC", known_name) if known_name else None
    name, name_source = known_name, ("csv" if known_name else None)
    lines_in = text.splitlines()
    if name is None:
        for line in lines_in:
            m = NAME_LABEL.match(line)
            if m:
                name, name_source = m.group(1).strip(), "label"
                break
    if name is None:  # weakest source: a name-shaped line among the first 3 non-empty, non-marker lines
        heads = [l for l in lines_in if l.strip() and not l.strip().startswith("[")][:3]
        guess = next((l for l in heads if looks_like_name(l)), None)
        if guess:
            name, name_source = guess.strip().strip("#").strip(), "first_line"

    lines_out, section, edu_lines = [], None, 0
    for line in lines_in:
        if NAME_LABEL.match(line):
            bump("full_name")
            lines_out.append(f"Candidate ID: {cand_id}")
            continue
        if section == "edu" and line.strip():
            edu_lines += 1
            if edu_lines > EDU_MAX_LINES:
                section = None
        if EDU_HEAD.match(line):
            section, edu_lines = "edu", 0
        elif REF_HEAD.match(line):
            section = "ref"
            lines_out.append(line)
            lines_out.append("[REFERENCES REDACTED]")
            bump("references")
            continue
        elif ANY_HEAD.match(line) and section:
            section = None
        if section == "ref":
            continue
        for cat, rx, repl in LINE_RULES:
            if rx.search(line):
                bump(cat)
                line = repl(line)
                break
        if section == "edu" and mask_grad_year:
            line, n = YEAR.subn("[YEAR]", line)
            if n:
                bump("graduation_year", n)
        lines_out.append(line)
    body = "\n".join(lines_out) + "\n"

    for cat, rx, token in (("email", EMAIL, "[EMAIL REDACTED]"), ("phone", PHONE, "[PHONE REDACTED]"),
                           ("social_url", URL, "[REDACTED]")):
        body, n = rx.subn(token, body)
        if n:
            bump(cat, n)
    if name:
        for v in name_variants(name):
            body, n = re.subn(re.escape(v), cand_id, body, flags=re.I)
            if n:
                bump("full_name", n)
    return body, counts, name, name_source


def privacy_gate(body: str, name: str | None) -> list[str]:
    remaining = []
    if EMAIL.search(body):
        remaining.append("email")
    if PHONE.search(body):
        remaining.append("phone")
    if URL.search(body):
        remaining.append("social_url")
    if GOV_ID.search(body):
        remaining.append("government_id")
    if re.search(r"(?im)^\s*(?:Signed|Signature|Ký tên|Người ký|Chữ ký)\s*:", body):
        remaining.append("signature")
    if re.search(r"Ngày sinh:\s*(?!\[REDACTED\])\S", body):
        remaining.append("date_of_birth")
    if name is None:
        remaining.append("full_name_unverified")
    else:
        flat = strip_accents(body).lower()
        if any(strip_accents(v).lower() in flat for v in name_variants(name)):
            remaining.append("full_name")
    return remaining


def run(run_dir: Path, mask_grad_year: bool = True, pattern: str = "CAND-*.md") -> list[dict]:
    src, out = run_dir / "01-input" / "cv-original", run_dir / "02-anonymized"
    out.mkdir(parents=True, exist_ok=True)
    vault_p = run_dir / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    csv_names = load_csv_names(run_dir, vault)
    results = []
    for f in sorted(src.glob(pattern)):
        cid = f.stem
        body, counts, name, name_source = anonymize(cid, f.read_text(encoding="utf-8"), csv_names.get(cid), mask_grad_year)
        remaining = privacy_gate(body, name)
        status = "approved" if not remaining else "blocked"
        report = {"candidate_id": cid, "pii_categories_detected": sorted(counts), "pii_removed": sum(counts.values()),
                  "pii_remaining": remaining, "ai_processing": status}
        (out / f"{cid}.privacy_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        ai_cv = out / f"{cid}.ai_cv.md"
        if status == "approved":
            ai_cv.write_text(body, encoding="utf-8")
        elif ai_cv.exists():
            ai_cv.unlink()  # never leave a stale copy that failed the gate this time
        entry = vault.setdefault(cid, {})
        entry.update({"full_name": name, "name_source": name_source,
                      "original_file": f"01-input/cv-original/{f.name}"})
        results.append({**report, "name_source": name_source})
    vault_p.write_text(json.dumps(vault, ensure_ascii=False, indent=2), encoding="utf-8")
    return results
