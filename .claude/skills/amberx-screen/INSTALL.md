# Cài AmberX trên máy mới

**Bản tiếng Anh:** [INSTALL_EN.md](INSTALL_EN.md)

Dùng được với bất kỳ tài khoản Claude nào. Không có gì trong repo gắn với một người hay một máy.

## 1. Cần có

- **Claude Code**: tab Code của Claude Desktop, hoặc CLI. Tab Chat trên claude.ai không đọc skill từ repo.
- **Git** và **Python 3.10 trở lên**.

## 2. Lấy code

```
git clone https://github.com/codypham01/AmberX_v2.0.git
cd AmberX_v2.0
```

Nếu repo để private, chủ repo phải thêm tài khoản GitHub của bạn làm collaborator.

## 3. Cài thư viện

```
pip install -r .claude/skills/amberx-screen/requirements.txt
```

Chỉ `pypdf` là bắt buộc. Các thư viện còn lại, nếu thiếu, chỉ tắt một tính năng: `openpyxl` (Excel), `reportlab` + `pillow` (PDF), `pypdfium2` (OCR).

## 4. OCR cho CV dạng scan (không bắt buộc)

Cài chương trình Tesseract, kèm dữ liệu tiếng Việt:

| Hệ điều hành | Lệnh |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR`, khi cài tick thêm **Vietnamese** |
| macOS | `brew install tesseract tesseract-lang` |
| Ubuntu / Debian | `sudo apt install tesseract-ocr tesseract-ocr-vie` |

Nếu Tesseract không nằm trong PATH, điền đường dẫn vào `ocr.tesseract_cmd` trong `amberx.local.json`.

## 5. Thiết lập và kiểm tra

```
python -I .claude/skills/amberx-screen/scripts/amberx.py setup
```

Lệnh này tạo `amberx.local.json` (đã gitignore, không lên GitHub) rồi chạy `doctor`. Dòng **MISSING** phải sửa; dòng **OPTIONAL** chỉ tắt một tính năng. Có thể điền thêm vào `amberx.local.json`:

| Trường | Dùng cho |
|---|---|
| `company_display_name` | Tin tuyển dụng, email và thư offer |
| `email_signature` | Chữ ký cuối email và thư offer |
| `timezone` | Giờ trong thư mời và file lịch (mặc định `Asia/Ho_Chi_Minh`) |
| `decided_by_label` | Ghi vào quyết định và Gate 1 (mặc định `recruiter`, không cần tên thật) |
| `integrations` | `auto` / `file` / `off` cho từng chức năng: `job_posting`, `email`, `calendar`, `cv_source` |
| `runs_dir` | Để dữ liệu chạy ở thư mục khác ngoài `runs/` |
| `report_language` | `vi` hoặc `en` cho báo cáo xuất ra |

## 6. Connector

Connector gắn với tài khoản Claude, không đi theo repo. Mỗi người tự kết nối connector của mình (ví dụ LinkedIn Hiring) trong phần cài đặt Connectors. Skill tự tìm connector theo chức năng; chưa kết nối thì skill ghi ra file để bạn tự gửi hoặc đăng.

## 7. Dùng

Mở thư mục repo trong Claude Code rồi nói "chấm điểm CV cho vị trí …" hoặc "screen these CVs". Toàn bộ luồng nằm trong [SKILL.md](SKILL.md).

### Gọi AmberX từ mọi thư mục (không bắt buộc)

Nối skill vào thư mục skill cấp người dùng. Đây là liên kết, không phải bản sao: sửa trong repo là có hiệu lực ngay, và dữ liệu vẫn nằm trong `runs/` của repo. Chạy từ thư mục gốc của repo:

Windows (PowerShell, không cần quyền admin):

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null; New-Item -ItemType Junction -Path "$HOME\.claude\skills\amberx-screen" -Target "$PWD\.claude\skills\amberx-screen"
```

macOS / Linux:

```
mkdir -p ~/.claude/skills && ln -s "$PWD/.claude/skills/amberx-screen" ~/.claude/skills/amberx-screen
```

Mở phiên Claude Code mới rồi gõ `/amberx-screen`. Nếu di chuyển hoặc đổi tên thư mục repo thì phải tạo lại liên kết.

## 8. Dữ liệu

- `runs/` chứa CV và tên thật; đã gitignore. Không copy thư mục này qua lại giữa các máy.
- Chạy CV thật của công ty cần sự cho phép của công ty.
