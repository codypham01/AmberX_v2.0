"""AmberX pilot - Bước 3: Kiểm tra output Claude + Scoring Engine tất định + sinh báo cáo.

Engine thật nằm ở .claude/skills/amberx-screen/scripts/score.py (dùng chung với skill).
File này chỉ chạy engine đó trên thư mục pilot. Pilot không có bước recruiter duyệt
requisition.json, nên không đòi trường approval.

Công thức: lấy 03-config/formula.json nếu có, không thì dùng công thức chỉ định bằng
--formula (mặc định amberx-default). Pilot không đọc công thức đang dùng trên máy,
nên kết quả giống nhau trên mọi máy.

Theo 02-BA-Specification/03 (scoring) và 05 (explainability), 04 §4.2 (validation chain).
Claude KHÔNG trả điểm; engine tính toàn bộ con số (AD-1).

Chạy: python -I 05-engine/score.py [--formula spec03-v1]   (từ thư mục 07-Pilot-Test-Run)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / ".claude" / "skills" / "amberx-screen" / "scripts"))
import formula as fm  # noqa: E402
import score as engine  # noqa: E402

engine.DEFAULT_REPORT_NOTE = (
    "> ⚠️ **DỮ LIỆU GIẢ LẬP.** JD, CV và output của Claude trong báo cáo này đều do người làm pilot tự tạo, "
    "không phải người thật và không gọi Claude API thật. Mục đích là kiểm thử quy trình và công thức chấm điểm.")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--formula", help="amberx-default (mặc định) hoặc spec03-v1; bỏ qua 03-config/formula.json")
    args = ap.parse_args()
    snap = ROOT / "03-config" / "formula.json"
    if args.formula:
        f = fm.load(args.formula)
    elif snap.exists():
        f = json.loads(snap.read_text(encoding="utf-8"))
    else:
        f = fm.load("amberx-default")
    _, problems = engine.main(ROOT, require_approval=False, formula=f)
    for p in problems:
        print(p)
