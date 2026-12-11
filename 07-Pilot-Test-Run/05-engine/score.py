"""AmberX pilot - Bước 3: Kiểm tra output Claude + Scoring Engine tất định + sinh báo cáo.

Engine thật nằm ở .claude/skills/amberx-screen/scripts/score.py (dùng chung với skill).
File này chỉ chạy engine đó trên thư mục pilot. Pilot không có bước recruiter duyệt
requisition.json, nên không đòi trường approval.

Theo 02-BA-Specification/03 (scoring) và 05 (explainability), 04 §4.2 (validation chain).
Claude KHÔNG trả điểm; engine tính toàn bộ con số (AD-1).

Chạy: python -I 05-engine/score.py   (từ thư mục 07-Pilot-Test-Run)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / ".claude" / "skills" / "amberx-screen" / "scripts"))
import score as engine  # noqa: E402

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _, problems = engine.main(ROOT, require_approval=False)
    for p in problems:
        print(p)
