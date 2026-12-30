"""AmberX job post: one approved content file, checked, then written out for each channel. Nothing is posted.

  09-outbox/job-post.json            the content Claude drafts from the JD and the approved criteria
  09-outbox/job-post/<channel>.txt   linkedin, jobboard, social, referral: ready to copy
  09-outbox/job-post/careers.html    a page with schema.org JobPosting data for the company website

Every requirement carries the JD line it comes from, and a requirement the JD does not hold is refused:
a post must not ask for more than the job does. Discriminatory wording stops the whole export.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import unicodedata
from pathlib import Path

import jdcheck
import plan

CHANNELS = ("linkedin", "jobboard", "social", "referral")
MODES = {"onsite": ("Tại văn phòng", "On-site"), "hybrid": ("Kết hợp", "Hybrid"), "remote": ("Từ xa", "Remote")}
EMPLOYMENT = {"full_time": ("Toàn thời gian", "Full-time", "FULL_TIME"), "part_time": ("Bán thời gian", "Part-time", "PART_TIME"),
              "contract": ("Hợp đồng có thời hạn", "Contract", "CONTRACTOR"), "internship": ("Thực tập", "Internship", "INTERN")}
LISTS = ("responsibilities", "must_have", "nice_to_have", "benefits", "process")
KEYS = {"lang", "title", "hook", "location", "work_mode", "employment", "salary", "apply", "deadline", *LISTS}
# LinkedIn's own advice: 4-6 bullets a section, and about 300 words in all.
MAX_BULLETS, MAX_WORDS = 6, 300
HYPE = re.compile(r"\b(ninja|rock ?star|guru|wizard|siêu nhân|chiến thần|hot|gấp|urgent)\b|!{1,}|[★🔥💥]", re.I)
T = {"vi": {"responsibilities": "Bạn sẽ làm gì", "must_have": "Yêu cầu", "nice_to_have": "Điểm cộng", "benefits": "Quyền lợi",
            "process": "Quy trình tuyển dụng", "where": "Địa điểm", "salary": "Lương", "apply": "Cách ứng tuyển",
            "deadline": "Hạn nộp", "talk": "Trao đổi khi phỏng vấn", "month": "/tháng",
            "refer": "Bạn có biết ai phù hợp không? Vui lòng hỏi ý họ trước, rồi mời họ ứng tuyển hoặc đồng ý để bạn gửi CV."},
     "en": {"responsibilities": "What you will do", "must_have": "What you need", "nice_to_have": "Nice to have", "benefits": "What we offer",
            "process": "Hiring process", "where": "Location", "salary": "Salary", "apply": "How to apply",
            "deadline": "Apply by", "talk": "Discussed at interview", "month": " per month",
            "refer": "Know someone who fits? Please ask them first, then invite them to apply or to let you share their CV."}}

TEMPLATE = {"lang": "vi", "title": "", "hook": "", "location": "", "work_mode": "", "employment": "full_time",
            "salary": {"show": True, "min": None, "max": None, "basis": "gross"},
            "responsibilities": [], "must_have": [{"text": "", "jd_quote": ""}], "nice_to_have": [{"text": "", "jd_quote": ""}],
            "benefits": [], "process": [], "apply": "", "deadline": ""}


def source_path(run: Path) -> Path:
    return run / "09-outbox" / "job-post.json"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def _text(item) -> str:
    return str(item.get("text", "") if isinstance(item, dict) else item).strip()


def check(post: dict, jd: str, band: dict | None = None, today: dt.date | None = None) -> list[tuple[str, str]]:
    """[(block | warn, message)]. Any block stops the export."""
    out, block, warn = [], lambda m: out.append(("block", m)), lambda m: out.append(("warn", m))
    today = today or dt.date.today()
    if set(post) - KEYS:
        block(f"unknown fields: {sorted(set(post) - KEYS)}")
    for k in ("title", "location", "apply"):
        if not str(post.get(k) or "").strip():
            block(f"{k} is empty")
    if post.get("lang") not in T:
        block("lang must be vi or en")
    if post.get("work_mode") not in MODES:
        block(f"work_mode must be one of {sorted(MODES)}")
    if post.get("employment") not in EMPLOYMENT:
        block(f"employment must be one of {sorted(EMPLOYMENT)}")
    for k in LISTS:
        if not isinstance(post.get(k) or [], list):
            block(f"{k} must be a list")
            return out
    for k in ("responsibilities", "must_have"):
        if not any(_text(i) for i in post.get(k) or []):
            block(f"{k} is empty")
    jd_n = _norm(jd)
    for k in ("must_have", "nice_to_have"):
        for i in post.get(k) or []:
            if not _text(i):
                continue
            q = _norm(str(i.get("jd_quote") or "")) if isinstance(i, dict) else ""
            if len(q) < 4 or q not in jd_n:
                block(f"{k} \"{_text(i)}\" has no matching line in the JD (jd_quote)")
    for k in LISTS:
        n = sum(bool(_text(i)) for i in post.get(k) or [])
        if n > MAX_BULLETS:
            warn(f"{k} has {n} bullets; {MAX_BULLETS} or fewer are read more")
    body = "\n".join([str(post.get("title") or ""), str(post.get("hook") or "")]
                     + ["- " + _text(i) for k in LISTS for i in post.get(k) or []])
    for f in jdcheck.check(body):
        if f["level"] == "block":
            block(f"discriminatory wording ({f['category']}): \"{f['match']}\"")
    title = str(post.get("title") or "")
    if HYPE.search(title) or (title.isupper() and len(title) > 12):
        warn("title: use the standard job title, without hype, capitals or exclamation marks; people search for it")
    if len(title) > 80:
        warn(f"title has {len(title)} characters; the end will be cut off on phones")
    words = len(body.split())
    if words > MAX_WORDS:
        warn(f"the post has {words} words; LinkedIn advises about {MAX_WORDS}")
    s = post.get("salary") or {}
    lo, hi = s.get("min"), s.get("max")
    if s.get("show"):
        if not (isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and 1_000_000 <= lo <= hi):
            block("salary: give min and max per month in full VND, or set show to false")
        else:
            if s.get("basis") not in plan.BASES:
                block("salary.basis must be gross or net")
            if hi > 2 * lo:
                warn("the salary range is wider than double; candidates cannot tell what to expect")
            if band and s.get("basis") == band["basis"] and (lo < band["min"] or hi > band["max"]):
                block(f"the salary is outside the approved band ({plan.money(band['min'])} - {plan.money(band['max'])})")
            elif band and s.get("basis") != band["basis"]:
                warn(f"the approved band is {band['basis']}, the post says {s.get('basis')}: check the figures")
    else:
        warn("no salary shown: pay is one of the parts candidates look for first")
    if post.get("deadline"):
        try:
            if plan.date(post["deadline"], "deadline") < today:
                block("the deadline has passed")
        except ValueError as e:
            block(str(e))
    if not any(_text(i) for i in post.get("benefits") or []):
        warn("no benefits listed")
    return out


def _salary(p: dict) -> str:
    t, s = T[p["lang"]], p.get("salary") or {}
    if not s.get("show"):
        return t["talk"]
    if p["lang"] == "vi":
        return f"{plan.money(s['min'])} - {plan.money(s['max'])}{t['month']} ({s['basis']})"
    return f"VND {s['min']:,.0f} - {s['max']:,.0f}{t['month']} ({s['basis']})"


def _facts(p: dict) -> list[str]:
    t, i = T[p["lang"]], p["lang"] == "en"
    return [f"{t['where']}: {p['location']} · {MODES[p['work_mode']][i]} · {EMPLOYMENT[p['employment']][i]}",
            f"{t['salary']}: {_salary(p)}"]


def _tail(p: dict) -> list[str]:
    t = T[p["lang"]]
    d = f"{plan.date(p['deadline']):%d/%m/%Y}" if p.get("deadline") else ""
    return [f"{t['apply']}: {p['apply']}"] + ([f"{t['deadline']}: {d}"] if d else [])


def render(p: dict, channel: str, company: str) -> str:
    t = T[p["lang"]]
    who = f" - {company}" if company else ""
    items = lambda k, n=99: [f"- {_text(i)}" for i in p.get(k) or [] if _text(i)][:n]  # noqa: E731
    section = lambda k, n=99: ["", t[k], *items(k, n)] if items(k) else []  # noqa: E731
    L = [p["title"] + who, ""]
    hook = [p["hook"].strip(), ""] if (p.get("hook") or "").strip() else []
    if channel == "social":  # short: what decides whether someone taps
        L += hook + _facts(p) + section("must_have", 3) + section("benefits", 3) + [""] + _tail(p)
    elif channel == "referral":
        L += [t["refer"], ""] + _facts(p) + section("must_have") + [""] + _tail(p)
    elif channel == "linkedin":
        L += hook + _facts(p) + [x for k in LISTS for x in section(k)] + [""] + _tail(p)
    else:  # job boards have one box per section
        L += _facts(p) + [x for k in LISTS for x in section(k)] + [""] + _tail(p)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(L)).strip() + "\n"


CAREERS_CSS = """:root{color-scheme:light dark}*{box-sizing:border-box}
body{margin:0;font:17px/1.65 system-ui,"Segoe UI",Roboto,Arial,sans-serif;background:light-dark(#fff,#151310);color:light-dark(#1c1a17,#f0ede8)}
main{max-width:44rem;margin:0 auto;padding:48px 20px 72px}h1{font-size:34px;line-height:1.2;margin:0 0 20px;letter-spacing:-.01em;text-wrap:balance}
h2{font-size:21px;line-height:1.3;margin:36px 0 10px}p{margin:0 0 12px}ul{margin:0;padding-left:22px}li{margin:6px 0}
.facts,.apply{background:light-dark(#fbf1e4,#2a2117);border-radius:12px;padding:16px 20px}.facts{margin-bottom:28px}.apply{margin-top:40px}
.facts p,.apply p{margin:4px 0;overflow-wrap:anywhere}.apply:empty{display:none}"""


def careers(p: dict, company: str, today: dt.date) -> str:
    e, t = html.escape, T[p["lang"]]
    body = f"<p>{e(p.get('hook') or '')}</p>" if p.get("hook") else ""
    for k in LISTS:
        li = "".join(f"<li>{e(_text(i))}</li>" for i in p.get(k) or [] if _text(i))
        body += f"<h2>{t[k]}</h2><ul>{li}</ul>" if li else ""
    ld = {"@context": "https://schema.org/", "@type": "JobPosting", "title": p["title"], "description": body,
          "datePosted": today.isoformat(), "employmentType": EMPLOYMENT[p["employment"]][2],
          "hiringOrganization": {"@type": "Organization", "name": company or "[company]"},
          "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": p["location"], "addressCountry": "VN"}}}
    if p.get("deadline"):
        ld["validThrough"] = p["deadline"]
    if p["work_mode"] == "remote":
        ld.update(jobLocationType="TELECOMMUTE", applicantLocationRequirements={"@type": "Country", "name": "VN"})
    s = p.get("salary") or {}
    if s.get("show"):
        ld["baseSalary"] = {"@type": "MonetaryAmount", "currency": "VND", "value": {
            "@type": "QuantitativeValue", "minValue": s["min"], "maxValue": s["max"], "unitText": "MONTH"}}
    data = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    facts = "".join(f"<p>{e(x)}</p>" for x in _facts(p))
    tail = "".join(f"<p>{e(x)}</p>" for x in _tail(p))
    return (f'<!DOCTYPE html>\n<html lang="{p["lang"]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{e(p["title"])}{e(" - " + company) if company else ""}</title><script type="application/ld+json">{data}</script>'
            f"<style>{CAREERS_CSS}</style></head>"
            f'<body><main><h1>{e(p["title"])}</h1><div class="facts">{facts}</div>{body}<div class="apply">{tail}</div></main></body></html>\n')


def run(run_dir: Path, company: str = "", today: dt.date | None = None) -> tuple[list[tuple[str, str]], list[str]]:
    """(findings, files written). Writes the empty content file first when there is none."""
    src = source_path(run_dir)
    if not src.exists():
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(json.dumps(TEMPLATE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return [("block", "job-post.json was created: fill it in from the JD and the approved criteria")], []
    jd_p = run_dir / "01-input" / "jd" / "jd.md"
    if not jd_p.exists():
        raise ValueError("no JD text yet: run `jdcheck` first")
    post = json.loads(src.read_text(encoding="utf-8"))
    found = check(post, jd_p.read_text(encoding="utf-8"), plan.load(run_dir).get("salary_band"), today)
    out = src.parent / "job-post"
    if any(lv == "block" for lv, _ in found):
        for c in CHANNELS:  # a post that no longer passes must not stay around ready to copy
            (out / f"{c}.txt").unlink(missing_ok=True)
        (out / "careers.html").unlink(missing_ok=True)
        return found, []
    if not company:
        found.append(("warn", "company_display_name is empty in amberx.local.json: the post has no company name"))
    out.mkdir(parents=True, exist_ok=True)
    for c in CHANNELS:
        (out / f"{c}.txt").write_text(render(post, c, company), encoding="utf-8")
    (out / "careers.html").write_text(careers(post, company, today or dt.date.today()), encoding="utf-8")
    return found, [f"{c}.txt" for c in CHANNELS] + ["careers.html"]
