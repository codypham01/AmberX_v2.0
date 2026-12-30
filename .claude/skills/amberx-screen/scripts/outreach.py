"""AmberX message drafts and calendar files. Made on this machine; nothing is sent.

  09-outbox/private/CAND-NNN_<kind>.eml   an email draft (opens as unsent where the mail app supports it)
  09-outbox/private/CAND-NNN_<kind>.txt   the same text to copy and paste
  09-outbox/private/CAND-NNN_offer.docx   the offer letter in Word
  09-outbox/private/CAND-NNN_<kind>.ics   the calendar file, also attached to the .eml

These files hold the real name and address, filled in from the identity vault and the original CV.
Claude never opens that folder, and nothing personal is returned for printing: only the CAND id and
what still has to be checked. A template never carries a score, a rank or a reason for rejection.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import decisions
import export
import offer
import plan

KINDS = ("call", "interview", "reject", "offer")
TIMED = {"call", "interview"}
# Which recorded decision a message needs. A draft follows the recruiter's decision, never the ranking.
NEEDS = {"interview": {"shortlist", "advance"}, "reject": {"reject"}, "offer": {"offer"}}  # an offer also needs approved terms (offer.py)
FIELDS = {"name", "job", "company", "when", "minutes", "where", "signature", "terms", "until"}
EXTS = ("eml", "txt", "ics", "docx")
MINUTES = {"call": 20, "interview": 60}
_ADDRESS = re.compile(r"(?<![\w.+-])[A-Za-z0-9][\w.+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", re.A)
_FIELD = re.compile(r"\{(\w+)\}")
_BLANK = re.compile(r"\[[^\]\n]+\]")
DAYS = {"vi": ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"),
        "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
BLANKS = {"vi": {"company": "[tên công ty]", "where": "[địa điểm hoặc link họp]", "signature": "[chữ ký của bạn]",
                 "name": "Anh/Chị"},
          "en": {"company": "[company name]", "where": "[place or meeting link]", "signature": "[your signature]",
                 "name": "Candidate"}}

# First line: the subject. Vietnamese greets with "Anh/Chị", so nobody's gender is guessed.
TEMPLATES = {
    ("call", "vi"): """Trao đổi nhanh về vị trí {job} - {company}

Kính gửi {name},

Cảm ơn Anh/Chị đã quan tâm đến vị trí {job} tại {company}. Chúng tôi muốn trao đổi qua điện thoại khoảng {minutes} phút để hiểu thêm về kinh nghiệm của Anh/Chị và trả lời các câu hỏi về công việc.

Thời gian đề xuất: {when}
Hình thức: {where}

Nếu thời gian này chưa phù hợp, Anh/Chị vui lòng gợi ý 2-3 khung giờ khác.

Trân trọng,
{signature}
""",
    ("interview", "vi"): """Thư mời phỏng vấn vị trí {job} - {company}

Kính gửi {name},

Cảm ơn Anh/Chị đã ứng tuyển vị trí {job} tại {company}. Chúng tôi trân trọng mời Anh/Chị tham gia buổi phỏng vấn:

Thời gian: {when} (khoảng {minutes} phút)
Địa điểm hoặc link: {where}

Anh/Chị vui lòng trả lời email này để xác nhận, hoặc gợi ý khung giờ khác nếu chưa phù hợp. Nếu cần hỗ trợ gì để buổi phỏng vấn thuận tiện hơn, Anh/Chị cứ cho chúng tôi biết.

Trân trọng,
{signature}
""",
    ("reject", "vi"): """Kết quả ứng tuyển vị trí {job} - {company}

Kính gửi {name},

Cảm ơn Anh/Chị đã dành thời gian ứng tuyển vị trí {job} tại {company}. Sau khi xem xét, chúng tôi rất tiếc chưa thể tiếp tục cùng Anh/Chị ở vị trí này.

Nếu muốn nhận thêm phản hồi, Anh/Chị có thể trả lời email này. Chúc Anh/Chị nhiều thành công trong công việc sắp tới.

Trân trọng,
{signature}
""",
    ("offer", "vi"): """Đề nghị làm việc vị trí {job} - {company}

Kính gửi {name},

Chúng tôi rất vui được mời Anh/Chị đảm nhận vị trí {job} tại {company}. Các điều khoản chính:

{terms}

Đề nghị có hiệu lực đến: {until}. Anh/Chị vui lòng trả lời email này, hoặc liên hệ nếu cần trao đổi thêm.

Trân trọng,
{signature}
""",
    ("call", "en"): """A quick call about the {job} role - {company}

Dear {name},

Thank you for your interest in the {job} role at {company}. We would like to have a call of about {minutes} minutes to learn more about your experience and answer your questions about the job.

Proposed time: {when}
How: {where}

If this does not suit you, please suggest two or three other times.

Kind regards,
{signature}
""",
    ("interview", "en"): """Interview invitation: {job} - {company}

Dear {name},

Thank you for applying for the {job} role at {company}. We are pleased to invite you to an interview:

Time: {when} (about {minutes} minutes)
Place or link: {where}

Please reply to confirm, or suggest another time if this does not suit you. If anything would make the interview easier for you, just let us know.

Kind regards,
{signature}
""",
    ("reject", "en"): """Your application for {job} - {company}

Dear {name},

Thank you for the time you put into applying for the {job} role at {company}. After careful consideration, we are sorry to say we will not be moving forward with you for this position.

If you would like feedback, you are welcome to reply to this email. We wish you every success.

Kind regards,
{signature}
""",
    ("offer", "en"): """Job offer: {job} - {company}

Dear {name},

We are delighted to offer you the {job} role at {company}. The main terms are:

{terms}

This offer is valid until {until}. Please reply to this email, or contact us if you would like to discuss it.

Kind regards,
{signature}
""",
}


def outbox(run: Path) -> Path:
    return run / "09-outbox" / "private"


def template(kind: str, lang: str, own: Path | None) -> str:
    """The user's own <kind>.<lang>.txt if there is one, else the built-in text. An unknown field is refused."""
    p = own / f"{kind}.{lang}.txt" if own else None
    text = p.read_text(encoding="utf-8-sig") if p and p.exists() else TEMPLATES[(kind, lang)]
    unknown = sorted(set(_FIELD.findall(text)) - FIELDS)
    if unknown:
        raise ValueError(f"template {kind}.{lang} has unknown fields {unknown}; allowed: {sorted(FIELDS)}")
    if not text.partition("\n")[0].strip() or not text.partition("\n")[2].strip():
        raise ValueError(f"template {kind}.{lang} needs a subject on the first line and a body below it")
    return text


def parse_at(text: str, tz_name: str, now: dt.datetime | None = None) -> dt.datetime:
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):  # Windows without the tzdata package
        if tz_name not in ("Asia/Ho_Chi_Minh", "Asia/Saigon", "Asia/Bangkok"):
            raise ValueError(f"unknown time zone {tz_name!r}; fix `timezone` or run: pip install tzdata") from None
        tz = dt.timezone(dt.timedelta(hours=7))
    try:
        at = dt.datetime.strptime(text.strip().replace("T", " "), "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    except ValueError:
        raise ValueError('--at must look like "2027-01-15 14:00"') from None
    if at <= (now or dt.datetime.now(dt.timezone.utc)):
        raise ValueError(f"{at:%Y-%m-%d %H:%M} is in the past")
    return at


def say_when(at: dt.datetime, lang: str) -> str:
    off = at.strftime("%z")
    gmt = f"GMT{off[0]}{int(off[1:3])}" + (f":{off[3:]}" if off[3:] != "00" else "")
    if lang == "vi":
        return f"{at:%H:%M}, {DAYS['vi'][at.weekday()]}, ngày {at:%d/%m/%Y} ({gmt})"
    return f"{at:%H:%M}, {DAYS['en'][at.weekday()]}, {at.day} {MONTHS[at.month - 1]} {at.year} ({gmt})"


def _ics_text(s: str) -> str:
    return re.sub(r"\r\n|\r|\n", r"\\n", s.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,"))


def _fold(line: str) -> str:
    """RFC 5545: at most 75 octets a line, never cutting a UTF-8 character."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(cur)
            cur, size = " ", 1
        cur, size = cur + ch, size + n
    return "\r\n".join(out + [cur])


def ics(uid: str, at: dt.datetime, minutes: int, summary: str, where: str) -> str:
    utc = lambda d: d.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AmberX//2.0//EN", "METHOD:PUBLISH", "BEGIN:VEVENT",
             f"UID:{uid}", f"DTSTAMP:{utc(dt.datetime.now(dt.timezone.utc))}",
             f"DTSTART:{utc(at)}", f"DTEND:{utc(at + dt.timedelta(minutes=minutes))}",
             f"SUMMARY:{_ics_text(summary)}"]
    if where:
        lines.append(f"LOCATION:{_ics_text(where)}")
    lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_text(summary)}", "TRIGGER:-PT30M", "END:VALARM",
              "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(map(_fold, lines)) + "\r\n"


def addresses(run: Path, cid: str) -> list[str]:
    p = run / "01-input" / "cv-original" / f"{cid}.md"
    text = p.read_text(encoding="utf-8") if p.exists() else ""
    return list(dict.fromkeys(m.group(0).rstrip(".-") for m in _ADDRESS.finditer(text)))


def draft(run: Path, cid: str, kind: str, cfg: dict, job: str, lang: str = "vi", at: str | None = None,
          minutes: int | None = None, where: str = "", replace: bool = False, own: Path | None = None) -> dict:
    """Write the files. Returns {'files': [names], 'check': [notes]}, with nothing personal in it."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    vault_p = run / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    if cid not in vault:
        raise ValueError(f"{cid} is not a candidate of this run")
    now = (decisions.latest(run).get(cid) or {}).get("decision")
    if kind in NEEDS and now not in NEEDS[kind]:
        raise ValueError(f"{cid}: `{kind}` needs the recorded decision {' or '.join(sorted(NEEDS[kind]))}, but it is "
                         f"{now or 'not decided yet'}. The user decides first, then `decide` records it")
    if kind == "call" and now in ("reject", "withdrawn", "accepted", "declined", "hired"):
        raise ValueError(f"{cid}: the recorded decision is {now}, so there is no call to invite to")
    use_email = (cfg.get("integrations") or {}).get("email") != "off"
    use_cal = (cfg.get("integrations") or {}).get("calendar") != "off" and kind in TIMED
    if not use_email and not use_cal:
        raise ValueError("drafts are switched off in amberx.local.json (integrations.email / calendar)")
    if kind not in TIMED and at:
        raise ValueError(f"`{kind}` has no appointment; leave out --at")
    if kind in TIMED and not at:
        raise ValueError(f'`{kind}` needs --at "2027-01-15 14:00"')
    minutes = MINUTES.get(kind, 0) if minutes is None else minutes
    if kind in TIMED and not 5 <= minutes <= 480:
        raise ValueError("--minutes must be between 5 and 480")
    terms = offer.ready(run, cid) if kind == "offer" else None
    start = parse_at(at, cfg.get("timezone") or "Asia/Ho_Chi_Minh") if at else None

    out = outbox(run)
    stem = f"{cid}_{kind}"
    if not replace and any((out / f"{stem}.{ext}").exists() for ext in EXTS):
        raise ValueError(f"{stem} already exists and may hold the user's edits; add --replace to write it again")

    check, blank = [], BLANKS[lang]
    entry = vault[cid]
    name = " ".join((entry.get("full_name") or "").split())
    if name.isupper():  # "TRẦN THU HẰNG" reads as shouting in a greeting
        name = name.title()
    if not name:
        check.append("no name found: the greeting is general")
    elif entry.get("name_source") not in ("csv", "label"):
        check.append("the name is a guess from the CV: check the greeting")
    mails = addresses(run, cid)
    if use_email and not mails:
        check.append("no email address found in the CV: fill in the recipient")
    elif use_email and len(mails) > 1:
        check.append(f"{len(mails)} email addresses in the CV, the first one is used: check the recipient")
    one = lambda s: " ".join(str(s or "").split())  # noqa: E731
    greet = name and (f"Anh/Chị {name}" if lang == "vi" else name)
    val = {"name": greet or blank["name"], "job": one(job), "company": one(cfg.get("company_display_name")) or blank["company"],
           "when": say_when(start, lang) if start else "", "minutes": str(minutes), "where": one(where) or blank["where"],
           "signature": (cfg.get("email_signature") or "").strip() or blank["signature"],
           "terms": "\n".join("- " + x for x in offer.terms_lines(terms, lang)) if terms else "",
           "until": f"{plan.date(terms['valid_until']):%d/%m/%Y}" if terms else ""}
    # One pass, so a name or a place that happens to contain {…} is never expanded again.
    subject_t, _, body_t = template(kind, lang, own).partition("\n")
    fill = lambda t: _FIELD.sub(lambda m: val[m.group(1)], t)  # noqa: E731
    subject, body = one(fill(subject_t)), fill(body_t).strip() + "\n"
    if use_email:
        # Blanks are read off the template and settings, never off a candidate's own text.
        todo = _BLANK.findall(subject_t + body_t) + [blank[k] for k in ("company", "where", "signature")
                                                     if val[k] == blank[k] and "{" + k + "}" in subject_t + body_t]
        if todo:
            check.append("still to fill in: " + ", ".join(dict.fromkeys(todo)))
    if start and start.weekday() >= 5:
        check.append("the appointment is on a weekend")
    if start and not 7 <= start.hour < 20:
        check.append("the appointment is outside 07:00-20:00")

    cal = None
    if use_cal:
        label = {"call": ("Trao đổi", "Call"), "interview": ("Phỏng vấn", "Interview")}[kind][lang == "en"]
        title = f"{label}: {one(job)}" + (f" - {one(cfg.get('company_display_name'))}" if cfg.get("company_display_name") else "")
        # The UID stays the same when the draft is replaced, so a calendar app can recognise the event.
        cal = ics(f"{run.name}-{stem}@amberx.local".lower(), start, minutes, title, one(where))
    files = {}
    if use_email:
        msg = EmailMessage()
        msg["Subject"] = subject
        if mails:
            msg["To"] = mails[0]
        msg["X-Unsent"] = "1"
        msg.set_content(body)
        if cal:
            msg.add_attachment(cal.encode("utf-8"), maintype="text", subtype="calendar",
                               filename="interview.ics" if kind == "interview" else "call.ics")
        files["eml"] = msg.as_bytes(policy=SMTP)
        to = {"vi": "Tới", "en": "To"}[lang]
        sub = {"vi": "Tiêu đề", "en": "Subject"}[lang]
        files["txt"] = f"{to}: {mails[0] if mails else ''}\n{sub}: {subject}\n\n{body}".encode("utf-8-sig")
    if cal:
        files["ics"] = cal.encode("utf-8")
    out.mkdir(parents=True, exist_ok=True)
    if terms and use_email:  # the same letter as a Word file, to print or sign
        export.write_docx([("h1", subject)] + [("bullet", x[2:]) if x.startswith("- ") else ("p", x) for x in body.splitlines()],
                          out / f"{stem}.docx")
        files["docx"] = (out / f"{stem}.docx").read_bytes()
    for ext in EXTS:
        p = out / f"{stem}.{ext}"
        if ext in files:
            p.write_bytes(files[ext])
        else:
            p.unlink(missing_ok=True)
    return {"files": [f"{stem}.{ext}" for ext in files], "check": check, "when": val["when"]}
