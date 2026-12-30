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
import difflib
import json
import re
import unicodedata
from pathlib import Path

import files

EMAIL = re.compile(r"[\w.+-]+[ \t]?@+[ \t]?[\w-]+\.[\w.-]+|[\w.+-]+\s?[(\[]\s?at\s?[)\]]\s?[\w-]+(?:\.|\s?[(\[]\s?dot\s?[)\]]\s?)[\w.-]+", re.I)
# Any grouping: 0912 34 56 78, 0912.345.678, (+84) 912-345-678, 84912345678, +1 415 555 0100.
_SEP = r"[ \t\u00a0.\-–()]*"
PHONE = re.compile(rf"(?<![\d.,/])\(?(?:(?:(?:\+|00)?84{_SEP}\d|0{_SEP}[1-9])(?:{_SEP}\d){{7,9}}|\+\d(?:{_SEP}\d){{8,13}})(?!\d)")
_DIGIT_WORD = r"(?:không|một|mốt|hai|ba|bốn|tư|năm|lăm|sáu|bảy|bẩy|tám|chín)"
PHONE_OTHER = re.compile(rf"(?<![\d/])0\d{{2,3}}/\d{{3}}/\d{{3,4}}(?![\d/])|"  # 0987/654/321
                         rf"\b{_DIGIT_WORD}(?:[ \t,.\-]+{_DIGIT_WORD}){{3,}}(?:[ \t.\-]*\d)*\b", re.I)  # spelled out
_MONTH_RANGE = re.compile(r"^0[1-9][ .\-–]+(?:19|20)\d\d[ .\-–]+(?:19|20)\d\d$")  # "03.2019 - 2021" is a date range
URL = re.compile(r"https?://\S+|\b(?:www\.)?(?:linkedin\.com|facebook\.com|fb\.com|github\.com|zalo\.me|t\.me)/\S+", re.I)
GOV_ID = re.compile(r"\b\d{12}\b|\b\d{9}\b|\b[A-Z]\d{7}\b")  # CCCD (12), CMND (9), passport

NAME_LABEL = re.compile(r"^\s*(?:(?:Họ tên|Họ và tên|Full name)\s*[:|]|(?:Tên|Name)\s*:)\s*([^|]+?)\s*(?:\|.*)?$", re.I)


def _lbl(*words):  # "Label: value", or "Label | value" from a table row
    return re.compile(r"^\s*(?:[-*•]\s*)?(?:" + "|".join(words) + r")\s*[:|]", re.I)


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


COUNTRIES = {"viet nam", "vietnam", "vn", "singapore", "malaysia", "thailand", "indonesia", "philippines", "japan",
             "korea", "south korea", "china", "taiwan", "hong kong", "india", "australia", "usa", "united states",
             "uk", "united kingdom", "germany", "france", "canada"}
_SUB_CITY = re.compile(r"\d|\b(?:phuong|xa|thi tran|quan|huyen|duong|pho|ngo|hem|to dan pho|khu pho|ap|thon|"
                       r"ward|district|street|road|st|rd|dist|p|q)\b", re.I)


def generalize_address(line: str) -> str:
    """Keep city + country only (spec 06 #3). A part that may be a street, ward or district -> redact."""
    parts = [p.strip(" .[]") for p in re.split(r"[:|]", line, maxsplit=1)[-1].split(",") if p.strip(" .[]")]
    parts = [p for p in parts if not re.fullmatch(r"\d{4,6}", p)]  # postal code
    if len(parts) >= 3:
        keep = parts[-2:] if strip_accents(parts[-1]).lower() in COUNTRIES else parts[-1:]
        if not any(_SUB_CITY.search(strip_accents(p)) for p in keep):
            return "Địa điểm: " + ", ".join(keep)
    return "Địa điểm: [REDACTED]"


# ---------------------------------------------------------------- identity details inside a sentence, no label needed
_DATE = r"(?:\d{1,2}\s?[/.\-]\s?\d{1,2}\s?[/.\-]\s?(?:19|20)?\d{2}|\d{1,2}\s+(?:tháng\s+)?[\wÀ-ỹ]{1,9}\s+(?:năm\s+)?(?:19|20)\d{2}|(?:19|20)\d{2})"
INLINE_RULES = [
    ("date_of_birth", re.compile(r"\b(?:sinh\s+n[ăa]m|n[ăa]m\s+sinh|ng[àa]y(?:\s+th[áa]ng(?:\s+n[ăa]m)?)?\s+sinh|sinh\s+ng[àa]y|"
                                 r"date\s+of\s+birth|birth\s?(?:date|day|year)|d\.?o\.?b\.?|born(?:\s+(?:in|on))?|sn)\W{0,4}" + _DATE, re.I),
     "[DOB REDACTED]"),
    ("date_of_birth", re.compile(r"(?<!tuyển )(?<!học )(?<!thí )(?<!phát )(?<!vệ )(?<!hy )(?<!tuyen )(?<!hoc )\bsinh\s+(?:19[4-9]\d|200\d)\b(?!\s*[-–]\s*\d)", re.I), "[DOB REDACTED]"),
    ("date_of_birth", re.compile(r"(?<![\d\-–])(?<!\d\s)\b(?:1[6-9]|[2-7]\d)\s*(?:tu[ổo]i\b|years?[\s-]+old\b|yrs?\s+old\b|y/o\b|y\.\s?o\b\.?)|"
                                 r"\b(?:tu[ổo]i|aged?)\s*[:|]?\s*[1-7]\d\b(?!\s*[-–%\d])", re.I), "[AGE REDACTED]"),
    ("protected_attribute", re.compile(r"\b(?:gi[ớo]i\s+t[íi]nh|gender|sex)\s*[:|\-]?\s*(?:nam|n[ữu]|male|female|kh[áa]c|other)\b", re.I), "[REDACTED]"),
    ("marital_status", re.compile(r"\b(?:(?:đã|da|chưa|chua)\s+(?:kết\s+hôn|ket\s+hon|lập\s+gia\s+đình|lap\s+gia\s+dinh|có\s+(?:gia\s+đình|con)\b)(?:\s*(?:và|,|-|–)?\s*(?:có\s+)?(?:\d|một|hai|ba|bốn)\s+(?:con|bé|cháu)\b)?|"
                                  r"độc\s+thân|doc\s+than|(?:đã\s+)?ly\s+hôn|có\s+(?:vợ|chồng)(?:\s*(?:và|,)?\s*\d+\s+(?:con|bé))?\b|"
                                  r"có\s+(?:\d+|một|hai|ba)\s+(?:con|bé|cháu)\b|(?:mẹ|bố|ba|cha)\s+của\s+(?:\w+\s+)?(?:con|bé|cháu)\b|đang\s+nuôi\s+con\b|(?:đang\s+)?mang\s+thai\b|"
                                  r"married\s+with\s+(?:\w+\s+)?(?:child|children|kids?)\b|(?:mother|father|mom|mum|dad)\s+of\s+(?:\d|one|two|three|four)\b|"
                                  r"single\s+(?:mom|mum|mother|dad|father|parent)\b(?:,?\s*(?:\d|one|two|three)\s+(?:child|children|kids?)\b)?|(?:đang\s+)?mang\s+bầu\b|"
                                  r"(?:un)?married\b(?=\s*(?:$|[,;|.)/•\-–]|with\s+(?:\w+\s+)?(?:child|children|kids?)\b))|divorced|"
                                  r"(?:status|tình\s+trạng)\s*[:|\-]\s*(?:single|married|engaged|độc\s+thân)|"
                                  r"(?:marital\s+status|(?:tình\s+trạng\s+)?hôn\s+nhân(?:\s+gia\s+đình)?)\s*[:|\-]?\s*(?!\[)\w+)", re.I), "[REDACTED]"),
    # A person's own leave or birth, not HR work on it: "xử lý chế độ thai sản" stays
    ("marital_status", re.compile(r"^\W*(?:(?:đang|đã|tạm)\s+)?nghỉ\s+(?:chế\s+độ\s+)?(?:thai\s+sản|sinh(?:\s+(?:con|em)\b|\s*$))|"
                                  r"\b(?:(?:đang|đã|tạm|tôi|mình)\s+nghỉ|sau(?:\s+khi)?(?:\s+nghỉ)?)\s+(?:chế\s+độ\s+)?thai\s+sản|\bđể\s+sinh\s+(?:con|em\s+bé)\b|"
                                  r"(?:^\W*|\b(?:on|took|after|my)\s+)(?:maternity|paternity|parental)\s+leave\b|"
                                  r"(?<=career\sbreak)\W+(?:for\s+)?(?:childcare|child\s+care|family|maternity|caring)\b", re.I), " [REDACTED]"),
    ("protected_attribute", re.compile(r"\bphái\s+(?:nam|nữ)\b|\bnhóm\s+máu\s+(?:AB|[ABO])\b[+-]?|\bngười\s+(?:tày|nùng|mường|khmer|h['’]?mông|ê\s+đê|gia\s+rai|chăm)\b", re.I), "[REDACTED]"),
    ("religion", re.compile(r"\bđạo\s+(?:phật|thiên\s+chúa|công\s+giáo|tin\s+lành|cao\s+đài|h[oò][aà]\s+hảo|hồi)\b", re.I), "[REDACTED]"),
    ("date_of_birth", re.compile(r"\bsinh\s+ngày\b[^,;|\[]{0,40}\b(?:19|20)\d{2}\b", re.I), "[DOB REDACTED]"),
    ("social_url", re.compile(r"\b(?:fb|facebook|insta(?:gram)?|ig|tiktok|telegram|twitter|threads)\s+@[\w.]{3,}", re.I), "[CONTACT REDACTED]"),
    ("email", re.compile(r"\b[\w.+-]{3,}\s+at\s+[\w-]+\s+dot\s+(?:com|vn|net|org|edu)\b(?:\s+dot\s+vn\b)?", re.I), "[EMAIL REDACTED]"),
    ("protected_attribute", re.compile(r"\b(?:cao\s+)?1\s?m\s?[4-9]\d\b|\bnặng\s+\d{2}\s?kg\b|\bsức\s+kho[ẻe]\s+(?:tốt|loại)\b|\bsức\s+khỏe\s+(?:tốt|loại)\b", re.I), "[REDACTED]"),
    ("religion", re.compile(r"\btheo\s+đạo\s+\w+(?:\s+(?:chúa|giáo|lành|đài|hảo))?|\b(?:tôn\s+giáo|religion)\s*[:|\-]?\s*(?:không|none|phật\s+giáo|công\s+giáo|thiên\s+chúa(?:\s+giáo)?|tin\s+lành|"
                            r"cao\s+đài|hoà\s+hảo|hòa\s+hảo|buddhis[mt]|catholic|christian|muslim|islam)\b", re.I), "[REDACTED]"),
    ("protected_attribute", re.compile(r"\b(?:dân\s+tộc|ethnicity)\s*[:|\-]?\s*(?:kinh|tày|thái|mường|khmer|hoa|nùng|h['’]?mông|dao|gia\s+rai|ê\s+đê)\b", re.I),
     "[REDACTED]"),
    ("place_of_origin", re.compile(r"\b(?:quê\s+quán|nguyên\s+quán|quê\s+(?:ở|tại)|quê(?=\s*[:|])|hộ\s+khẩu(?:\s+thường\s+trú)?)\s*[:|\-]?\s*(?!\[)[^,;|\n]+", re.I), "[REDACTED]"),
    ("messaging_id", re.compile(r"\b(?:skype|telegram|viber|whatsapp|zalo|wechat)(?:\s+id)?(?:\s*[:|]\s*(?!\[)[\w.+:@-]{3,}|\s+(?=\w*[._\d])[\w.+:@-]{4,})", re.I), "[CONTACT REDACTED]"),
    ("social_url", re.compile(r"\b(?:fb|facebook|insta(?:gram)?|ig|tiktok)\s*[:|]\s*(?!\[|https?:|www\.)[\w.@/-]{3,}|"
                              r"\b(?:linkedin|github|behance)\s*[:|]\s*(?!\[|https?:|www\.|\w+\.com)(?=[\w./-]*[\d._/-])[\w./-]{3,}", re.I),
     "[CONTACT REDACTED]"),
    ("government_id", re.compile(r"\b(?:MST|mã\s+số\s+thuế|tax\s+(?:code|id))(?:\s+(?:cá\s+nhân|TNCN))?\W{0,3}\d{10}(?:-\d{3})?\b", re.I), "[ID REDACTED]"),
]
# Only in the personal block at the top of a CV, where a bare value carries identity.
HEADER_LINES = 12
_SEGMENT = re.compile(r"\s*(?:[|•·;,/]|\s[-–]\s)\s*")
_BARE_ATTR = re.compile(r"^(?:nam|n[ữu]|male|female|single|married|độc thân)$", re.I)
_FULL_DATE = re.compile(r"(?<![\d/])\d{1,2}[/.\-]\d{1,2}[/.\-](?:(?:19|20)\d{2}|\d{2})(?!\d)")
_HEADER_AGE = re.compile(r"(?<![\w-])[2-6]\dt(?!\w)", re.I)  # "32t"
_NAME_YEAR = re.compile(r"^(\W*[^\d(]{3,45})\((?:19[5-9]\d|200\d)\)(?=\W*$)")  # "Trần Văn An (1991)"
_BIRTH_YEAR = re.compile(r"^(?:19[5-9]\d|200\d)$")
_STREET = re.compile(r"\b(?:căn hộ|chung cư|ktx|ký túc xá|phòng|toà|tòa|apartment|apt\.?|block|lô|tầng|tháp)\s+[A-Z]{0,2}\d[\w.\-]*|"
                     r"\d.*\b(?:đường|phố|phường|quận|huyện|ngõ|ngách|hẻm|số nhà|street|road|ward|district|st\.|[PQ]\.?\s?\d{1,2})\b|"
                     r"\b(?:đường|phố|phường|quận|ngõ|hẻm|số nhà)\b.*\d", re.I)
_ADDRESS_NO_COLON = re.compile(r"^\s*(?:[-*•]\s*)?(?:địa\s+chỉ|dia\s+chi|address|chỗ\s+ở(?:\s+hiện\s+tại)?)\s+(?!email)(?=\S)", re.I)


# Default-deny in the personal block: "Label: value" is redacted unless the label is about work. Listing every
# personal label ("Phái", "Thường trú", "Gmail"...) never ends; listing the work ones does.
_FIELD = re.compile(r"^(\s*(?:[-*•]\s*)?)([^\W\d_][^:|\[\]]{0,38}?)\s*(:|\||\s[-–]\s)\s*(?=\S)(.+)$")
_WORK_LABEL = re.compile(
    r"\b(?:vi tri|chuc danh|chuc vu|cap bac|nganh|nghe|chuyen (?:mon|nganh)|kinh nghiem|ky nang|cong (?:cu|nghe|viec|ty)|du an|he thong|phan mem|"
    r"chung chi|bang cap|hoc van|trinh do|truong|ngoai ngu|ngon ngu|tieng|muc tieu|tom tat|gioi thieu|the manh|linh vuc|luong|thoi gian|"
    r"hinh thuc|dia diem|san sang|bao truoc|position|title|role|level|industry|profession|experience|skills?|tools?|tech(?:nolog\w+)?|stack|"
    r"company|employer|projects?|modules?|certificat\w+|education|degree|major|university|languages?|english|objective|summary|profile|"
    r"expertise|specialt\w+|domain|salary|notice|availability|location|sap|erp|candidate id)\b", re.I)
_PERSONAL_AREA = re.compile(r"thong tin|lien he|contact|personal|ho so|ly lich|curriculum|resume|\bcv\b", re.I)


def redact_personal_field(line: str, bump) -> str:
    m = _FIELD.match(line)
    if not m or len(m.group(4)) > 80:  # a long value is prose, not a personal field
        return line
    lead, label, sep, value = m.groups()
    value = mask_contacts(value, lambda cat, n=1: None)  # a plain phone or email keeps its own marker, set later
    if _WORK_LABEL.search(strip_accents(label)) or re.fullmatch(r"(?:\s*[|,;•·/-]?\s*\[[A-Z ]+\])+\s*", value):
        return line
    if sep.strip() in ("-", "–") and len(label.split()) > 2:  # "Senior Consultant ABC - Leader" is not a field
        return line
    if sep.strip() in ("-", "–", "|") and not _PERSONAL_LABEL.search(strip_accents(label)):
        return line
    bump("personal_field")
    return f"{lead}{label.strip()}: [REDACTED]"


# With "-" or "|" between them, two words may just be two facts, so the label itself must be personal.
_PERSONAL_LABEL = re.compile(r"\b(?:ten|ho|sinh|tuoi|phai|gt|sex|gender|nam|nu|age|dan toc|ton giao|dao|quoc tich|nationality|gia dinh|family|hon nhan|"
                             r"marital|status|tinh trang|tru|dia chi|address|home|que|suc khoe|health|cao|nang|height|weight|mail|phone|tel|mobile|"
                             r"dt|sdt|skype|zalo|facebook|fb|cmnd|cccd|cmtnd|passport|ho chieu)\b", re.I)


def mask_inline(line: str, bump, header: bool = False) -> str:
    """Identity details that sit inside a line. `header`: this line is in the personal block at the top."""
    for cat, rx, token in INLINE_RULES:
        line, n = rx.subn(token, line)
        if n:
            bump(cat, n)
    m = _ADDRESS_NO_COLON.match(line)
    if m and re.search(r"[\d,]", line):
        bump("exact_address")
        return generalize_address(line[m.end():])
    if not header:
        return line
    line, n = _FULL_DATE.subn("[DOB REDACTED]", line)
    if n:
        bump("date_of_birth", n)
    if _STREET.search(line) and not line.lstrip().startswith("Địa điểm:"):
        segs = re.split(r"\s*[|•·;]\s*", line)
        for i, seg in enumerate(segs):
            if _STREET.search(seg):
                segs[i] = generalize_address(seg)
                bump("exact_address")
        line = " | ".join(segs)
    line, n = _NAME_YEAR.subn(r"\1[DOB REDACTED]", line)
    if n:
        bump("date_of_birth", n)
    line, n = _HEADER_AGE.subn("[AGE REDACTED]", line)
    if n:
        bump("date_of_birth", n)
    segs = [x.strip() for x in _SEGMENT.split(line)]
    if len(YEAR.findall(line)) == 1:  # a lone year among the personal details, not a period
        for seg in filter(_BIRTH_YEAR.match, segs):
            line = line.replace(seg, "[DOB REDACTED]")
            bump("date_of_birth")
    for seg in _SEGMENT.split(line):
        if _BARE_ATTR.match(seg.strip()):
            line = re.sub(r"(?<![^\W\d_])(?<![^\W\d_] )" + re.escape(seg.strip()) + r"(?![^\W\d_])", "[REDACTED]", line, count=1)
            bump("protected_attribute")
    return line


def _is_phone(t: str) -> bool:
    """Not a date range, and long enough: "năm một, năm hai" is not a spelled-out number."""
    return not _MONTH_RANGE.match(t.strip()) and len(re.findall(rf"\d|\b{_DIGIT_WORD}\b", t, re.I)) >= 8


def mask_contacts(body: str, bump) -> str:
    def phone(m):
        if not _is_phone(m.group(0)):
            return m.group(0)
        bump("phone")
        return "[PHONE REDACTED]"

    for cat, rx, token in (("email", EMAIL, "[EMAIL REDACTED]"), ("social_url", URL, "[REDACTED]")):
        body, n = rx.subn(token, body)
        if n:
            bump(cat, n)
    body = PHONE_OTHER.sub(phone, PHONE.sub(phone, body))
    body, n = GOV_ID.subn("[ID REDACTED]", body)
    if n:
        bump("government_id", n)
    return body


def name_regex(name: str) -> re.Pattern:
    """Every variant of the name as whole words, any spacing between the parts."""
    alts = [r"[ \t\u00a0._\-]+".join(map(re.escape, v.split())) for v in name_variants(name)]  # also "Oanh.Phan", "phan_kim_oanh"
    toks = name.split()
    if len(toks) >= 2:  # initials: "Le Q. Huy", "L.Q. Huy", "Q.Huy", "Huy L."
        given = "(?:" + "|".join({re.escape(toks[-1]), re.escape(strip_accents(toks[-1]))}) + ")"
        ini = ["(?:" + "|".join({re.escape(t), re.escape(strip_accents(t)), re.escape(t[0]) + r"\.?", re.escape(strip_accents(t[0])) + r"\.?"}) + ")"
               for t in toks[:-1]]
        gap = r"[ \t\u00a0]*"
        alts.append(gap.join(ini) + gap + given)
        alts.append(re.escape(strip_accents(toks[-2][0])) + r"\.[ \t]*" + given)
        family = sorted({toks[0], strip_accents(toks[0])})
        pairs = [(f, g) for f in family for g in sorted({toks[-1], strip_accents(toks[-1])})]
        # "Phan Oanh": capitals required, or "Đỗ … Long" would also hide "do long"
        alts.append("(?-i:" + "|".join(re.escape(t(f)) + r"[ \t]+" + re.escape(t(g)) for f, g in pairs for t in (str.title, str.upper)) + ")")
        alts.append(given + r"[ \t]+" + re.escape(strip_accents(toks[0][0])) + r"\.")
    return re.compile(r"(?<![^\W\d_])(?:" + "|".join(alts) + r")(?![^\W\d_])", re.I)


def called_name_regex(name: str) -> re.Pattern | None:
    """The given or family name alone, only where the wording shows it is a person: "Ms Hằng", "mình là Hằng"."""
    toks = {t for t in (name.split()[-1], name.split()[0]) if len(t) >= 2}
    toks |= {strip_accents(t) for t in toks}
    toks |= {t.upper() for t in toks}
    if not toks:
        return None
    lead = (r"(?i:\b(?:Mr|Mrs|Ms|Miss|anh|chị|em|cô|bà|ông|bạn|tôi là|mình là|em là|tên là|tên gọi:?|my name is|i am|i'm|call me|nickname:?)\.?[ \t]+)")
    return re.compile(lead + "(?:" + "|".join(map(re.escape, sorted(toks, key=len, reverse=True))) + r")(?![^\W\d_])")


EDU_HEAD = re.compile(r"^\s*#*\s*(?:Học vấn|Trình độ học vấn|Education|Academic background)\s*:?\s*$", re.I)
REF_HEAD = re.compile(r"^\s*#*\s*(?:Người tham chiếu|Tham chiếu|References?|Referees?)\s*:?\s*$", re.I)
KNOWN_HEADS = (r"Kinh nghiệm(?: làm việc)?|Quá trình công tác|(?:Work |Professional )?Experience|Employment(?: history)?|"
               r"Kỹ năng(?: khác| chuyên môn)?|(?:Technical |Other )?Skills|Chứng chỉ|Certifications?|Ngoại ngữ|Languages?|"
               r"Dự án|Projects?|Tóm tắt|(?:Professional )?Summary|Profile|Mục tiêu(?: nghề nghiệp)?|(?:Career )?Objective|"
               r"Hoạt động|Activities|Sở thích|Interests|Hobbies|Giải thưởng|Awards?|Thành tích|Achievements?|"
               r"Thông tin cá nhân|Personal (?:information|details)|Đào tạo|Training|Courses?|Khoá học|Khóa học")
_MD_OR_CAPS_HEAD = re.compile(r"^\s*(?:#{1,6}\s+\S|[A-ZÀ-Ỹ][A-ZÀ-Ỹ /&]{2,40}:?\s*$)")  # case-sensitive on purpose
_KNOWN_HEAD = re.compile(r"^\s*#*\s*(?:" + KNOWN_HEADS + r")\s*:?\s*$", re.I)


_PERSONAL_HEAD = re.compile(r"^\s*#*\s*(?:Thông tin cá nhân|Personal (?:information|details)|Profile)\s*:?\s*$", re.I)


class _AnyHead:
    @staticmethod
    def match(line):
        return _MD_OR_CAPS_HEAD.match(line) or _KNOWN_HEAD.match(line)


ANY_HEAD = _AnyHead
EDU_MAX_LINES = 8  # safety: an education block rarely runs longer; never mask work dates by accident
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def plain(s: str) -> str:
    """One written form for the same text, so a rule cannot be dodged by how a file stores it: NFC accents, full-width
    digits and letters as normal ones, any space as a space, and no invisible or control characters."""
    s = "".join(chr(ord(c) - 0xFEE0) if "\uff01" <= c <= "\uff5e" else c for c in unicodedata.normalize("NFC", s))
    return "".join(" " if unicodedata.category(c) == "Zs" else c for c in s
                   if c in "\n\t\r\f\v\x85" or unicodedata.category(c) not in ("Cf", "Cc", "Co", "Cs"))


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
    if len(toks) >= 3:
        vs.add(" ".join(toks[-2:]))                   # Minh Khoa
        vs.add(" ".join([toks[0]] + toks[-2:]))       # Phan Kim Oanh, of Phan Thị Kim Oanh
        vs.add("".join(toks))                         # NguyenMinhKhoa, as in a handle or file name
        vs.add("".join([toks[-1]] + toks[:-1]))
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


def read_csv(path: Path) -> list[dict]:
    """Rows of a CSV saved by hand or by Excel, which writes ";" instead of "," on a Vietnamese Windows."""
    text = files.read_text(path)
    head = text.split("\n", 1)[0]
    return list(csv.DictReader(text.splitlines(), delimiter=";" if head.count(";") > head.count(",") else ","))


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
    for row in read_csv(p):
        key = (row.get("file") or "").strip().replace("\\", "/")
        cid = by_src.get(key) or (base[key][0] if len(base.get(key, [])) == 1 else None)
        if cid and (row.get("full_name") or "").strip():
            out[cid] = row["full_name"].strip()
    return out


def _alike(a: str, b: str) -> bool:
    """Close enough to be one name with a typo, so a heading on the first line never replaces the name the user gave."""
    a, b = (strip_accents(t).lower().strip("# ") for t in (a, b))
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.7


def anonymize(cand_id: str, text: str, known_name: str | None = None, mask_grad_year: bool = True):
    counts: dict[str, int] = {}

    def bump(cat, n=1):
        counts[cat] = counts.get(cat, 0) + n

    text = plain(text)
    known_name = " ".join(plain(known_name).split()) if known_name else None
    name, name_source = known_name, ("csv" if known_name else None)
    lines_in = text.splitlines()
    if name and not name_regex(name).search(text):  # a typo, or Excel wrote "Tr?n An": look for the real name as well
        name, name_source = None, "csv_not_in_cv"
    if name is None:
        for line in lines_in:
            m = NAME_LABEL.match(line)
            if m:
                name, name_source = m.group(1).strip(), "label"
                break
    if name is None:  # weakest source: a name-shaped line among the first 3 non-empty, non-marker lines
        heads = [l for l in lines_in if l.strip() and not l.strip().startswith("[")][:3]
        guess = next((l for l in heads if looks_like_name(l) and (not known_name or _alike(l, known_name))), None)
        if guess:
            name, name_source = guess.strip().strip("#").strip(), "first_line"
    name = name or known_name

    lines_out, section, edu_lines = [], None, 0
    header_left, personal, seen = HEADER_LINES, True, 0  # personal: still in the block above the first section
    for line in lines_in:
        if NAME_LABEL.match(line):
            bump("full_name")
            lines_out.append(f"Candidate ID: {cand_id}")
            header_left -= 1
            continue
        if _KNOWN_HEAD.match(line) and not _PERSONAL_HEAD.match(line):
            header_left, personal = 0, False
        elif seen >= 2 and _MD_OR_CAPS_HEAD.match(line) and not _PERSONAL_AREA.search(strip_accents(line)):
            personal = False
        seen += bool(line.strip())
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
        line = mask_inline(line, bump, header=header_left > 0)
        if personal and header_left > 0:
            line = redact_personal_field(line, bump)
        if line.strip():
            header_left -= 1
        if section == "edu" and mask_grad_year:
            line, n = YEAR.subn("[YEAR]", line)
            if n:
                bump("graduation_year", n)
        lines_out.append(line)
    body = "\n".join(lines_out) + "\n"

    body = mask_contacts(body, bump)
    if name:
        body, n = name_regex(name).subn(cand_id, body)
        if n:
            bump("full_name", n)
        rx = called_name_regex(name)
        if rx:
            body, n = rx.subn(cand_id, body)
            if n:
                bump("full_name", n)
    body = re.sub(r"\b(?:Mr|Mrs|Ms|Miss)\.?[ \t]+(?=" + re.escape(cand_id) + ")", "", body)
    return body, counts, name, name_source


def privacy_gate(body: str, name: str | None) -> list[str]:
    remaining = []
    if EMAIL.search(body):
        remaining.append("email")
    if any(_is_phone(m.group(0)) for rx in (PHONE, PHONE_OTHER) for m in rx.finditer(body)):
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
        if name_regex(strip_accents(name)).search(strip_accents(body)):
            remaining.append("full_name")
    return remaining


# Looser than the masking rules on purpose: a hit does not block the CV, it tells a person which line to look at.
SUSPICIOUS = [
    ("phone_or_id", re.compile(r"(?<![\d/])\d(?:[ .\-()]?\d){8,14}(?!\d)")),
    ("birth_or_age", re.compile(r"\bsinh\b.{0,12}\b(?:19|20)\d\d\b|\bthế hệ \dx\b|\bsinh năm\b|\bnăm sinh\b|\btuổi\b|\bborn\b|\byears old\b", re.I)),
    ("family_or_gender", re.compile(r"\bkết hôn\b|\bgia đình\b|\bgiới tính\b|\bvợ\b|\bchồng\b|\bcon nhỏ\b|\bcủa \w+ bé\b|\bmarital\b|\bgender\b|\bthai sản\b|\b(?:mater|pater)nity\b", re.I)),
    ("address", re.compile(r"\bđịa chỉ\b|\bsố nhà\b|\bphường\b|\bngõ\b|\bhẻm\b", re.I)),
]
_YEARS_ONLY = re.compile(r"^(?:(?:19|20)\d\d[ .\-()]*)+$")


def lines_to_check(body: str) -> list[dict]:
    """[{category, line}] that may still hold identity details. Never the text itself."""
    out = []
    for i, line in enumerate(body.splitlines(), 1):
        bare = re.sub(r"\[[A-Z ]*(?:REDACTED|REMOVED)\]", "", line)
        if line.strip().startswith("Ngày sinh: [REDACTED]") or line.startswith("Tình trạng hôn nhân: [REDACTED]"):
            continue
        for cat, rx in SUSPICIOUS:
            m = rx.search(bare)
            if m and not (cat == "phone_or_id" and _YEARS_ONLY.match(m.group(0))):
                out.append({"category": cat, "line": i})
    return out


def outdated(run_dir: Path) -> list[str]:
    """Candidates whose masked CV differs from what today's rules (or names file) would write. Ids only, writes nothing."""
    vault_p = run_dir / "01-input" / "identity_vault.json"
    if not vault_p.exists():
        return []
    csv_names = load_csv_names(run_dir, json.loads(vault_p.read_text(encoding="utf-8")))
    old = []
    for f in sorted((run_dir / "02-anonymized").glob("CAND-*.ai_cv.md")):
        cid = f.name.split(".")[0]
        src = run_dir / "01-input" / "cv-original" / f"{cid}.md"
        if src.exists():
            text, now = src.read_text(encoding="utf-8"), f.read_text(encoding="utf-8")
            if all(anonymize(cid, text, csv_names.get(cid), grad)[0] != now for grad in (True, False)):  # with or without --keep-grad-year
                old.append(cid)
    return old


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
        check = lines_to_check(body) if status == "approved" else []
        if check:
            report["lines_to_check"] = check
        (out / f"{cid}.privacy_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        ai_cv = out / f"{cid}.ai_cv.md"
        if status == "approved":
            if not ai_cv.exists() or ai_cv.read_text(encoding="utf-8") != body:  # an unchanged CV keeps its date
                ai_cv.write_text(body, encoding="utf-8")
        elif ai_cv.exists():
            ai_cv.unlink()  # never leave a stale copy that failed the gate this time
        entry = vault.setdefault(cid, {})
        entry.update({"full_name": name, "name_source": name_source,
                      "original_file": f"01-input/cv-original/{f.name}"})
        results.append({**report, "name_source": name_source})
    vault_p.write_text(json.dumps(vault, ensure_ascii=False, indent=2), encoding="utf-8")
    return results
