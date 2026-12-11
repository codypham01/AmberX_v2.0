"""AmberX hiring scaffolds (C1-C3): files Claude fills in, built from the approved criteria.

  08-hiring/intake.md              C1: intake with the hiring manager, before requisition.json
  08-hiring/interview-kit.md       C2: one section per approved criterion; questions and
                                   anchors are drafted by Claude, ratings are given by people
  08-hiring/debrief/CAND-NNN.md    C3: interview notes matched to the same criteria

Nothing here scores, rates or decides. Existing files are never overwritten, so a
re-run only adds what is missing (for example a debrief for a newly shortlisted candidate).
"""
from __future__ import annotations

import json
from pathlib import Path

import decisions as dec

INTAKE = """# Intake - {req}

Ghi lại cuộc trao đổi với hiring manager trước khi soạn tiêu chí. Không ghi tên ứng viên nào.

| Mục | Nội dung |
|---|---|
| Vị trí, cấp bậc | |
| Vì sao tuyển (thay người / mở mới) | |
| Kết quả cần đạt trong 6-12 tháng đầu | |
| Bắt buộc (không có thì không làm được việc) | |
| Ưu tiên (có thì tốt hơn) | |
| Không được dùng làm tiêu chí | tuổi, giới tính, hôn nhân, sức khoẻ, tôn giáo, dân tộc, quê quán, ngoại hình |
| Hình thức, địa điểm làm việc | |
| Khoảng lương | |
| Số vòng phỏng vấn, người phỏng vấn | |
| Hạn tuyển | |

Sau intake: Claude soạn `03-config/requisition.json` từ bảng này và JD, rồi dừng ở Gate 1.
"""


def _expected(ev: dict) -> str:
    parts = []
    for k, v in (ev or {}).items():
        parts.append(f"{k}: {', '.join(map(str, v)) if isinstance(v, list) else v}")
    return "; ".join(parts) or "-"


def kit(cfg: dict) -> str:
    lines = [f"# Interview kit - {cfg['requisition_id']} - {cfg.get('job_title', '')}", "",
             f"Dựa trên tiêu chí đã duyệt (criteria v{cfg.get('criteria_version')}). Cùng một bộ câu hỏi cho mọi ứng viên.",
             "Người phỏng vấn tự chấm theo thang 1-4 ở từng tiêu chí; Claude không chấm.",
             "Không hỏi về tuổi, giới tính, hôn nhân, con cái, sức khoẻ, tôn giáo, dân tộc, quê quán.", ""]
    for c in cfg.get("criteria") or []:
        lines += [f"## {c['name']} ({c['weight_pct']}%, {c.get('classification', '')})",
                  f"Kỳ vọng: {_expected(c.get('expected_value'))}", "",
                  "Câu hỏi (Claude soạn, 2-3 câu hành vi hoặc tình huống):", "1. TODO", "2. TODO", "",
                  "Mốc chấm (Claude soạn, người phỏng vấn dùng):",
                  "| Mức | Bằng chứng trông như thế nào |", "|---|---|",
                  "| 1 - chưa đạt | TODO |", "| 2 - một phần | TODO |", "| 3 - đạt | TODO |", "| 4 - vượt | TODO |", ""]
    return "\n".join(lines)


def debrief(cfg: dict, cid: str) -> str:
    lines = [f"# Debrief - {cid} - {cfg['requisition_id']}", "",
             "Dán ghi chú phỏng vấn vào mục Ghi chú (chỉ dùng mã ứng viên, không ghi tên). Claude xếp từng ý vào tiêu chí,",
             "ghi rõ ý nào chưa có bằng chứng và chỗ người phỏng vấn khác ý nhau. Điểm 1-4 do người phỏng vấn điền.", "",
             "## Ghi chú", "", "(dán ở đây)", "",
             "| Tiêu chí | Bằng chứng từ ghi chú | Còn thiếu | Điểm (người điền) |", "|---|---|---|---|"]
    lines += [f"| {c['name']} | | | |" for c in cfg.get("criteria") or []]
    lines += ["", "## Bất đồng giữa người phỏng vấn", "", "## Cần hỏi thêm", ""]
    return "\n".join(lines)


def run(run_dir: Path) -> list[str]:
    cfg = json.loads((run_dir / "03-config" / "requisition.json").read_text(encoding="utf-8"))
    base = run_dir / "08-hiring"
    (base / "debrief").mkdir(parents=True, exist_ok=True)
    made = []

    def put(path: Path, text: str):
        if not path.exists():
            path.write_text(text, encoding="utf-8")
            made.append(str(path.relative_to(run_dir)).replace("\\", "/"))

    put(base / "intake.md", INTAKE.format(req=cfg["requisition_id"]))
    if (cfg.get("approval") or {}).get("approved_at"):
        put(base / "interview-kit.md", kit(cfg))
        for cid, rec in dec.latest(run_dir).items():
            if rec["decision"] in ("shortlist", "advance"):
                put(base / "debrief" / f"{cid}.md", debrief(cfg, cid))
    return made
