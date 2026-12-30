"""Scoring formulas: the built-in ones in <skill>/scoring/, and each user's own.

A formula holds only the tunable parameters of the scoring engine (how unknown
criteria count, the scale for matched / partial criteria, the thin-CV rule, ...).
The locked principles (no auto-reject, no protected attributes, quotes required,
anonymise first, weighted sum) are not parameters and cannot be switched off.

A user's formulas live in <repo>/amberx.local/formulas/<id>@<version>.json
(git-ignored). Which formula is active, and when the user confirmed it, is kept
in amberx.local.json under "formula". `score` refuses to run until the user has
confirmed one, and copies it into the run (03-config/formula.json) so a run is
always re-scored with the formula it was first scored with.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import localcfg

HERE = Path(__file__).resolve().parent
BUILTIN_DIR = HERE.parent / "scoring"
BUILTIN = ("amberx-default", "amberx-evidence", "spec03-v1")
DEFAULT_REF = "amberx-default@1"
LOCAL_DIR = localcfg.REPO / "amberx.local" / "formulas"
ID_RX = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")

LOCKED_VI = [
    "Máy không tự loại ứng viên. Ứng viên luôn hiện trong báo cáo, kèm lý do; người dùng quyết định.",
    "Không chấm theo tuổi, giới tính, ngoại hình, quê quán, hôn nhân, tôn giáo, dân tộc, sức khoẻ hay thuộc tính được bảo vệ khác.",
    "Mỗi tiêu chí phải có trích dẫn nguyên văn từ CV, hoặc ghi rõ là chưa có thông tin. Trích dẫn không có trong CV bị loại.",
    "CV được ẩn danh trước khi gửi AI. Claude không trả điểm; engine tính mọi con số.",
    "Điểm tổng là tổng có trọng số; tổng trọng số bằng 100.",
]

# key -> (type, check, message). Nested keys use dots.
SCHEMA = {
    "unknown.policy": (str, lambda v: v in ("neutral", "zero", "exclude"), "neutral, zero hoặc exclude"),
    "unknown.neutral_value": ((int, float), lambda v: 0 <= v <= 100, "0–100"),
    "unknown.show_range": (bool, None, "true/false"),
    "matched.experience_scale": (str, lambda v: v in ("above_threshold", "flat"), "above_threshold hoặc flat"),
    "matched.base": ((int, float), lambda v: 50 <= v <= 100, "50–100"),
    "matched.max_bonus": ((int, float), lambda v: 0 <= v <= 50, "0–50"),
    "matched.full_bonus_at_excess_ratio": ((int, float), lambda v: 0.1 <= v <= 5, "0.1–5"),
    "partial.min": ((int, float), lambda v: 0 <= v <= 100, "0–100"),
    "partial.max": ((int, float), lambda v: 0 <= v <= 100, "0–100"),
    "thin_cv.enabled": (bool, None, "true/false"),
    "thin_cv.min_known_criteria_pct": ((int, float), lambda v: 0 <= v <= 100, "0–100"),
    "thin_cv.min_known_weight_pct": ((int, float), lambda v: 0 <= v <= 100, "0–100"),
    "unknown_hard_rule": (str, lambda v: v in ("needs_review", "warning"), "needs_review hoặc warning"),
    "score_penalty.enabled": (bool, None, "true/false"),
    "needs_review_ranked_after_verified": (bool, None, "true/false"),
}
# Optional blocks: a formula without them scores as before. A block that is there must be complete.
_PCT = ((int, float), lambda v: 0 <= v <= 100, "0–100")
OPTIONAL = {
    "evidence": {f"evidence.{k}": _PCT for k in ("mentioned", "dated", "owned", "proven")},
    "logistics_separate": {"logistics_separate": (bool, None, "true/false")},
    "groups": {"groups.call_first_min": _PCT, "groups.backup_min": _PCT},
}
META = {"formula_id", "version", "label", "based_on", "created_at"}


def _get(d: dict, dotted: str):
    for part in dotted.split("."):
        if not isinstance(d, dict) or part not in d:
            return KeyError
        d = d[part]
    return d


def _leaves(d: dict, prefix="") -> set[str]:
    out = set()
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out |= _leaves(v, key + ".")
        else:
            out.add(key)
    return out


def validate(f: dict) -> list[str]:
    """Problems that make a formula unusable. Empty list = OK."""
    errs = []
    if not isinstance(f, dict):
        return ["công thức phải là một object JSON"]
    if not ID_RX.match(str(f.get("formula_id", ""))):
        errs.append("formula_id: chỉ chữ thường, số và '-', 2–41 ký tự")
    schema = {**SCHEMA, **{k: v for block, keys in OPTIONAL.items() if block in f for k, v in keys.items()}}
    extra = _leaves(f) - set(schema) - META
    if extra:
        errs.append(f"trường lạ (không phải tham số đổi được): {sorted(extra)}")
    for key, (typ, ok, msg) in schema.items():
        v = _get(f, key)
        if v is KeyError:
            errs.append(f"thiếu {key}")
        elif isinstance(v, bool) and typ is not bool or not isinstance(v, typ):
            errs.append(f"{key}: sai kiểu, cần {msg}")
        elif ok and not ok(v):
            errs.append(f"{key} = {v!r}: cần {msg}")
    if not errs:
        if f["partial"]["min"] >= f["partial"]["max"]:
            errs.append("partial.min phải nhỏ hơn partial.max")
        if f["matched"]["base"] + f["matched"]["max_bonus"] > 100:
            errs.append("matched.base + matched.max_bonus không được vượt 100")
        ev, g = f.get("evidence"), f.get("groups")
        if ev and not f["unknown"]["neutral_value"] <= ev["mentioned"] <= ev["dated"] <= ev["owned"] <= ev["proven"]:
            errs.append("evidence: phải tăng dần mentioned ≤ dated ≤ owned ≤ proven, và mentioned ≥ unknown.neutral_value")
        if g and g["backup_min"] >= g["call_first_min"]:
            errs.append("groups.backup_min phải nhỏ hơn groups.call_first_min")
    return errs


def ref_of(f: dict) -> str:
    return f"{f['formula_id']}@{f['version']}"


def _local_versions(fid: str) -> list[int]:
    if not LOCAL_DIR.exists():
        return []
    return sorted(int(p.stem.split("@")[1]) for p in LOCAL_DIR.glob(f"{fid}@*.json") if p.stem.split("@")[1].isdigit())


def load(ref: str) -> dict:
    """'amberx-default', 'amberx-default@1', 'my-formula' (latest) or 'my-formula@3'."""
    fid, _, ver = ref.partition("@")
    if fid in BUILTIN:
        f = json.loads((BUILTIN_DIR / ("default.json" if fid == "amberx-default" else f"{fid}.json")).read_text(encoding="utf-8"))
        if ver and int(ver) != f["version"]:
            raise ValueError(f"{fid} chỉ có phiên bản {f['version']}")
        return f
    versions = _local_versions(fid)
    if not versions:
        raise ValueError(f"không có công thức '{fid}' (có sẵn: {', '.join(BUILTIN)}, hoặc công thức đã lưu)")
    v = int(ver) if ver else versions[-1]
    if v not in versions:
        raise ValueError(f"{fid} không có phiên bản {v} (có: {versions})")
    return json.loads((LOCAL_DIR / f"{fid}@{v}.json").read_text(encoding="utf-8"))


def state(cfg: dict | None = None) -> dict:
    cfg = cfg or localcfg.load()
    st = cfg.get("formula") or {}
    return {"active": st.get("active") or DEFAULT_REF, "confirmed_at": st.get("confirmed_at"),
            "confirmed_ref": st.get("confirmed_ref")}


def active(cfg: dict | None = None) -> tuple[dict, bool]:
    """(active formula, whether the user has confirmed exactly this formula and version)."""
    st = state(cfg)
    f = load(st["active"])
    return f, bool(st["confirmed_at"]) and st["confirmed_ref"] == ref_of(f)


def _write_state(**kw):
    if localcfg.PATH.exists():
        data = json.loads(localcfg.PATH.read_text(encoding="utf-8"))
    else:
        data = localcfg.defaults()
        data.pop("_comment", None)
    data["formula"] = {**(data.get("formula") or {}), **kw}
    localcfg.PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def use(ref: str) -> dict:
    f = load(ref)
    _write_state(active=ref_of(f), confirmed_at=None, confirmed_ref=None)
    return f


def accept() -> dict:
    f, _ = active()
    _write_state(active=ref_of(f), confirmed_at=dt.date.today().isoformat(), confirmed_ref=ref_of(f))
    return f


def save(path: Path) -> dict:
    f = json.loads(Path(path).read_text(encoding="utf-8"))
    if f.get("formula_id") in BUILTIN:
        raise ValueError(f"không được ghi đè công thức có sẵn '{f['formula_id']}'; đặt formula_id khác")
    f["version"] = (_local_versions(str(f.get("formula_id", ""))) or [0])[-1] + 1
    f.setdefault("created_at", dt.date.today().isoformat())
    f.setdefault("label", f"Công thức {f.get('formula_id')}")
    f.setdefault("based_on", None)
    errs = validate(f)
    if errs:
        raise ValueError("; ".join(errs))
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    (LOCAL_DIR / f"{ref_of(f)}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_state(active=ref_of(f), confirmed_at=None, confirmed_ref=None)
    return f


def list_all() -> list[str]:
    out = [ref_of(load(b)) for b in BUILTIN]
    if LOCAL_DIR.exists():
        out += sorted(p.stem for p in LOCAL_DIR.glob("*@*.json"))
    return out


def describe(f: dict) -> str:
    """Plain-language Vietnamese description to read out to the user."""
    u, m, p, t = f["unknown"], f["matched"], f["partial"], f["thin_cv"]
    unk = {"neutral": f"tính {u['neutral_value']:g} điểm (chưa biết, chờ hỏi khi gọi sàng lọc)",
           "zero": "tính 0 điểm (coi như không có)",
           "exclude": "bỏ ra khỏi phép tính, chấm trên các tiêu chí còn lại"}[u["policy"]]
    if m["experience_scale"] == "above_threshold":
        full = 1 + m["full_bonus_at_excess_ratio"]
        exp = (f"vừa đạt ngưỡng được {m['base']:g} điểm, vượt ngưỡng được cộng thêm tới {m['max_bonus']:g} "
               f"(đủ điểm cộng khi gấp {full:g} lần ngưỡng, ví dụ yêu cầu 5 năm thì {5 * full:g} năm)")
    else:
        exp = f"đạt là {m['base']:g} điểm, không phân biệt vượt ngưỡng nhiều hay ít"
    ev, g, more = f.get("evidence"), f.get("groups"), []
    if ev:
        exp = "theo độ mạnh của bằng chứng (mục i), không thưởng thêm theo số năm; thiếu năm thì nhân với tỉ lệ đạt"
        more.append(f"  i. Kinh nghiệm và từng kỹ năng yêu cầu: chỉ nhắc tên hoặc tự khai {ev['mentioned']:g} điểm; có công việc hoặc dự án kèm thời gian "
                    f"{ev['dated']:g}; nêu rõ phần việc mình phụ trách {ev['owned']:g}; phụ trách và có quy mô hoặc kết quả {ev['proven']:g}. "
                    f"Kỹ năng CV không nhắc tới: {u['neutral_value']:g}. Năm dùng gần nhất chỉ hiện ra, không tính điểm.")
    if f.get("logistics_separate"):
        more.append("  k. Địa điểm: không tính vào điểm; hiện thành cờ \"Hỏi trước\". Trọng số còn lại được chia lại cho đủ 100.")
    if g:
        more.append(f"  l. Xếp nhóm: Gọi trước (từ {g['call_first_min']:g} điểm, không vướng gì), Gọi để hỏi rõ (còn điều phải xác minh hoặc vướng địa điểm), "
                    f"Dự phòng (từ {g['backup_min']:g} điểm), Chưa phù hợp. Máy không loại ai.")
    lines = [
        f"Công thức: {f['label']} ({ref_of(f)})",
        "",
        "PHẦN KHOÁ CỨNG (không đổi được, cần bạn xác nhận đã biết):",
        *[f"  {i}. {x}" for i, x in enumerate(LOCKED_VI, 1)],
        "",
        "PHẦN ĐỔI ĐƯỢC:",
        f"  a. Tiêu chí CV không nhắc tới: {unk}.",
        f"  b. Hiện khoảng điểm (thấp nhất–cao nhất) khi còn tiêu chí chưa biết: {'có' if u['show_range'] else 'không'}.",
        f"  c. Tiêu chí kinh nghiệm đạt: {exp}. Tiêu chí khác đạt: {m['base'] + m['max_bonus']:g} điểm.",
        f"  d. Đạt một phần{' (các tiêu chí khác)' if ev else ''}: {p['min']:g} + {p['max'] - p['min']:g} × tỉ lệ đạt (ví dụ có 2/4 kỹ năng = {p['min'] + (p['max'] - p['min']) * 0.5:g}).",
        ("  e. CV mỏng: dưới {:g}% số tiêu chí hoặc dưới {:g}% trọng số có thông tin thì gắn \"Cần xem xét\", "
         "độ tin cậy Thấp; điểm không bị trừ.".format(t["min_known_criteria_pct"], t["min_known_weight_pct"])
         if t["enabled"] else "  e. CV mỏng: không gắn gì, chấm như bình thường."),
        ("  f. Luật bắt buộc chưa xác minh được (ví dụ chỉ có một câu tự khai): gắn \"Cần xem xét\" và đưa vào câu hỏi gọi sàng lọc."
         if f["unknown_hard_rule"] == "needs_review" else "  f. Luật bắt buộc chưa xác minh được: chỉ cảnh báo."),
        ("  g. Luật kiểu trừ điểm: được dùng; mức trừ đặt ở từng luật khi duyệt tiêu chí."
         if f["score_penalty"]["enabled"] else "  g. Luật kiểu trừ điểm: tắt; luật đó chỉ còn là cảnh báo. Thiếu nhiều hay ít đã thể hiện qua điểm tiêu chí."),
        f"  h. Ứng viên \"Cần xem xét\" xếp sau người đã đủ thông tin: {'có' if f['needs_review_ranked_after_verified'] else 'không, xếp theo điểm'}.",
        *more,
        "",
        "Trọng số, luật bắt buộc và ngưỡng band đặt theo từng vị trí khi duyệt tiêu chí, không nằm trong công thức.",
    ]
    return "\n".join(lines)
