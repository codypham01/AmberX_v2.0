"""AmberX words for people: every code the engine writes, in Vietnamese and English, with its tone.

One place, so the HTML, Excel, Word and PDF reports say the same thing and a new code cannot show up as
"undefined" or as a raw English word. The pilot's markdown report (score.py) keeps its own wording.
"""
from __future__ import annotations

import decisions

# code: (Vietnamese, English)
WORDS = {
    "band": {"excellent": ("Xuất sắc", "Excellent"), "strong": ("Mạnh", "Strong"), "good": ("Tốt", "Good"),
             "moderate": ("Trung bình", "Moderate"), "low": ("Thấp", "Low"), "needs_review": ("Cần xem xét", "Needs review")},
    "group": {"call_first": ("Gọi trước", "Call first"), "call_clarify": ("Gọi để hỏi rõ", "Call to clarify"),
              "backup": ("Dự phòng", "Backup"), "not_fit": ("Chưa phù hợp", "Not a fit yet")},
    "depth": {"none": ("CV nói là chưa có", "CV says no"), "absent": ("CV không nhắc", "Not mentioned"),
              "mentioned": ("Chỉ nhắc hoặc tự khai", "Named or self-claimed"), "dated": ("Có dự án, thời gian", "Dated work"),
              "owned": ("Phụ trách rõ", "Own responsibility"), "proven": ("Có quy mô, kết quả", "Scale or result")},
    "confidence": {"high": ("Cao", "High"), "medium": ("Trung bình", "Medium"), "low": ("Thấp", "Low")},
    "state": {"matched": ("Đạt", "Met"), "partially_matched": ("Đạt một phần", "Partly met"), "not_matched": ("Không đạt", "Not met"),
              "unknown": ("Chưa rõ", "Unknown"), "met": ("Đạt", "Met"), "not_met": ("Không đạt", "Not met")},
    "source": {"cv_explicit": ("Có trong CV", "In the CV"), "ai_inferred": ("AI suy luận", "Inferred by AI"),
               "candidate_stated": ("Ứng viên nói khi gọi", "Said on the call"), "missing": ("", "")},
    "mandatory": {"passed": ("Đạt", "Met"), "warning": ("Cần xác minh", "To verify"),
                  "failed_penalty": ("Không đạt, trừ điểm", "Not met, points off"), "failed_hard": ("Không đạt", "Not met")},
    "concern": {"validation_needed": ("Cần xác minh", "To verify"), "confirmed_concern": ("Lo ngại có bằng chứng", "Concern with evidence")},
    "decision": {"shortlist": ("Vào shortlist", "Shortlisted"), "advance": ("Đi tiếp", "Advanced"), "hold": ("Tạm giữ", "On hold"),
                 "reject": ("Từ chối", "Rejected"), "offer": ("Đã offer", "Offered"), "accepted": ("Nhận offer", "Offer accepted"),
                 "declined": ("Không nhận offer", "Offer declined"), "hired": ("Đã đi làm", "Started"),
                 "withdrawn": ("Ứng viên rút", "Withdrawn")},
    "stage": {"screening": ("Sàng lọc", "Screening"), "phone_screen": ("Gọi sàng lọc", "Phone screen"), "interview": ("Phỏng vấn", "Interview"),
              "final": ("Vòng cuối", "Final round"), "offer": ("Offer", "Offer"), "onboarding": ("Nhận việc", "Onboarding")},
    "reason": {k: v[:2] for k, v in decisions.REASONS.items()},
    "result": decisions.RESULTS,
    "channel": {"linkedin": ("LinkedIn",) * 2, "topcv": ("TopCV",) * 2, "vietnamworks": ("VietnamWorks",) * 2, "careerviet": ("CareerViet",) * 2,
                "itviec": ("ITviec",) * 2, "topdev": ("TopDev",) * 2, "facebook": ("Facebook",) * 2, "zalo": ("Zalo",) * 2,
                "referral": ("Giới thiệu", "Referral"), "website": ("Website công ty", "Company website"), "agency": ("Săn người", "Agency"),
                "talent_pool": ("Kho ứng viên", "Talent pool"), "other": ("Khác", "Other"), "unknown": ("Chưa ghi nguồn", "Not recorded")},
}
TONES = {"good": ("matched", "met", "passed", "accepted", "hired", "call_first"),
         "warn": ("partially_matched", "needs_review", "warning", "failed_penalty", "validation_needed", "hold", "call_clarify"),
         "bad": ("not_matched", "not_met", "failed_hard", "reject", "declined", "withdrawn")}
TONE_OF = {code: tone for tone, codes in TONES.items() for code in codes}


def say(kind: str, code: str | None, lang: str = "vi") -> str:
    """The word for a code. An unknown code is shown as it is rather than hidden."""
    return WORDS[kind].get(code, (code or "",) * 2)[lang == "en"]


def tag(score: dict, lang: str = "vi") -> str:
    """The group when the formula sorts into groups, else the band."""
    return say("group", score["group"], lang) if score.get("group") else say("band", score["band"], lang)


def kind_of_years(field: str) -> str:
    """sap_years -> SAP, project_management_years -> project management"""
    return " ".join(w.upper() if len(w) <= 3 else w for w in field.removesuffix("_years").split("_"))


def depth(d: dict, lang: str = "vi") -> str:
    last, name = d.get("last_used"), d["item"]
    if name.endswith("_years"):  # sap_years -> Kinh nghiệm SAP
        kind = kind_of_years(name)
        name = f"{kind} experience" if lang == "en" else f"Kinh nghiệm {kind}"
    return f"{name}: {say('depth', d['level'], lang)}" + (f" ({'gần nhất' if lang != 'en' else 'last'} {last})" if last else "")


def table(kind: str, lang: str = "vi") -> dict[str, str]:
    return {code: say(kind, code, lang) for code in WORDS[kind]}


def tones(lang: str = "vi") -> dict[str, str]:
    """{word: tone}, to colour a cell that already holds the word."""
    return {say(k, c, lang): TONE_OF[c] for k in ("state", "mandatory", "band", "group", "decision") for c in WORDS[k] if c in TONE_OF}
