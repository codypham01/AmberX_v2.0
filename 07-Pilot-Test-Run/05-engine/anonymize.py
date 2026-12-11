"""AmberX pilot - Bước 1: Ẩn danh hoá CV + Privacy Gate.

Engine thật nằm ở .claude/skills/amberx-screen/scripts/anonymize.py (dùng chung với skill).
File này chỉ chạy engine đó trên thư mục pilot, giữ nguyên hành vi của lần chạy thử đầu:
không che năm tốt nghiệp, để output Claude giả lập (viết tay) vẫn khớp trích dẫn.

Đọc 01-input/cv-original/*.md, sinh:
  - 02-anonymized/<id>.ai_cv.md            (bản duy nhất được phép gửi cho Claude)
  - 02-anonymized/<id>.privacy_report.json (chỉ ghi loại PII + số lượng, KHÔNG ghi giá trị)
  - 01-input/identity_vault.json          (liên kết candidate_id <-> danh tính, tách khỏi luồng AI)

Chạy: python -I 05-engine/anonymize.py   (từ thư mục 07-Pilot-Test-Run)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / ".claude" / "skills" / "amberx-screen" / "scripts"))
import anonymize as engine  # noqa: E402

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for r in engine.run(ROOT, mask_grad_year=False):
        # Log chỉ dùng candidate_id, không bao giờ in giá trị PII (spec §61)
        print(f"{r['candidate_id']}: removed={r['pii_removed']} categories={r['pii_categories_detected']} gate={r['ai_processing']}")
