# 06 — AmberX 2.0: phạm vi và những gì đã làm

**Ngày:** 2026-12-11 · **Bản tiếng Anh:** [06-amberx-2.0_EN.md](06-amberx-2.0_EN.md) · **Dựa trên:** [05 — nghiên cứu tự động hoá TA](05-ta-automation-research.md)

## 1. Mục tiêu

AmberX 2.0 là skill `amberx-screen` mở rộng từ giai đoạn 1. Hai mục tiêu:
1. Chạy được trên **máy, tài khoản Claude, LinkedIn và email khác nhau**, không cần sửa gì.
2. Phủ các việc quanh bước chấm điểm mà không cần DB: xuất báo cáo, kiểm tra JD, soạn tin, phiếu câu hỏi, ghi quyết định, intake, bộ câu hỏi phỏng vấn, debrief.

## 2. Đã làm

| # | Việc | Cách làm | Lệnh / file |
|---|---|---|---|
| A1 | Gộp code, máy khác clone về là dùng được | Skill nằm trong repo, không có đường dẫn tuyệt đối hay thông tin tài khoản | `.claude/skills/amberx-screen/` |
| A2 | Gọi connector theo chức năng | Skill nêu chức năng (đăng tin, email, lịch), Claude tìm công cụ đang kết nối có chức năng đó | [integrations.md](../.claude/skills/amberx-screen/references/integrations.md) |
| A3 | Không có connector thì xuất ra file | Tin tuyển dụng ghi vào `09-outbox/job-post.md` | như trên |
| A4 | Cấu hình riêng cho từng máy | `amberx.local.json` ở gốc repo, đã gitignore: tên công ty, văn phòng, chữ ký, múi giờ, chế độ connector, đường dẫn Tesseract | `setup` |
| A5 | Kiểm tra máy | Báo thiếu gì và lệnh cài cho Windows, macOS, Linux | `doctor`, [INSTALL.md](../.claude/skills/amberx-screen/INSTALL.md) |
| B1 | Nhận thêm loại file | CV scan và ảnh (OCR bằng Tesseract), thư mục con, file ZIP (đọc trong bộ nhớ, chặn đường dẫn `..`, giới hạn dung lượng), JD dạng XLSX hoặc dán text | `prepare` |
| B2 | Xuất báo cáo | CSV, Excel (4 sheet, có lọc), Word, PDF; chỉ có mã `CAND-…`; chặn chèn công thức vào ô | `export` |
| B3 | JD Check và soạn tin | Bắt chữ phân biệt đối xử (tuổi, giới tính, ngoại hình, hôn nhân, hộ khẩu, sức khoẻ…), thiếu hình thức làm việc, thiếu lương, quá nhiều yêu cầu, tiêu chí chấm mà JD không nhắc. Tin LinkedIn: chỉ xem trước, người dùng tự đăng | `jdcheck`, `09-outbox/` |
| B4 | Phiếu câu hỏi sàng lọc | Lấy từ `why_not_items`, luật bắt buộc còn `unknown`, tiêu chí không có thông tin. Không gọi AI | `export` |
| B5 | Ghi quyết định | Log chỉ thêm, không sửa: quyết định, vòng, lý do, nguồn, vùng, điểm lúc quyết định. Từ chối lý do có tên thật, email, số điện thoại hoặc thuộc tính được bảo vệ | `decide`, `06-output/decisions.jsonl` |
| C1–C3 | Intake, bộ câu hỏi phỏng vấn, debrief | Tạo khung từ tiêu chí đã duyệt; Claude điền; người phỏng vấn tự chấm. Dùng plugin Hiring Interviews nếu có | `kit`, [hiring-workflow.md](../.claude/skills/amberx-screen/references/hiring-workflow.md) |

Dữ liệu ghi trong B5 là đầu vào cho báo cáo 3.0 (vùng, nguồn, funnel), để khi làm 3.0 đã có sẵn vài tháng dữ liệu.

## 3. Đã kiểm thử (dữ liệu giả lập)

- Pilot `07-Pilot-Test-Run` chạy lại: mọi file output giống hệt từng byte.
- Bộ test `REQ-TEST-001`: bản ẩn danh và bảng xếp hạng giống hệt trước khi nâng cấp.
- Xuất báo cáo: Word, Excel, PDF mở được; PDF hiện đúng tiếng Việt; quét 11 file output không thấy tên thật hay email.
- Ghi quyết định: từ chối đủ 6 loại lý do sai (tuổi, email, tên thật có dấu và không dấu, lý do quá ngắn, mã ứng viên không tồn tại, giới tính + hôn nhân).
- JD Check: JD mẫu có chữ phân biệt đối xử bị bắt đủ 6 nhóm; JD sạch có "Việt Nam", "miền Nam", "năm kinh nghiệm" không bị báo nhầm.
- Đọc file: ZIP (kể cả thư mục trong ZIP), thư mục con, ZIP hỏng, ZIP lồng nhau, đường dẫn `..`, PDF scan, ảnh, JD XLSX; mã ứng viên giữ nguyên khi chạy lại.
- Clone mới vào thư mục trống: `setup`, `doctor`, pilot chạy được.

## 4. Chưa kiểm được

- **OCR thật:** máy dựng chưa cài Tesseract. Đã kiểm phần dựng ảnh trang PDF; phần nhận chữ cần chạy trên máy đã cài.
- **Tài khoản khác:** chưa thử với tài khoản Claude, LinkedIn khác. Skill không phụ thuộc tài khoản, nhưng cần chạy thật để xác nhận.
- **Chất lượng đánh giá:** vẫn chưa có phép thử mù (D2).

## 5. Chưa làm trong 2.0

| Việc | Lý do |
|---|---|
| Thư mời, thư từ chối, đề xuất lịch (C4, C5) | Spec 00 §4.2 đang để ngoài phạm vi; chờ quyết định |
| Chốt công thức điểm (D1: phát hiện #2, #3, #8, #15) | Việc của người dùng; **không dùng điểm với ứng viên thật trước khi chốt** |
| Hỏi luật sư (D3) | Bắt buộc trước khi dùng CV thật |
| DB, dashboard, tìm lại ứng viên | 3.0, cần dữ liệu tích luỹ |

## 6. Nâng cấp trong 2.0 (2026-12-29)

Vẫn là phiên bản 2.0. Công thức, trọng số và các luật khoá cứng không đổi; pilot chạy lại cho kết quả giống hệt.

| Việc | Trước | Nay |
|---|---|---|
| Ẩn danh | Sót SĐT viết nhóm khác, năm sinh, tuổi, giới tính, hôn nhân, địa chỉ khi không có nhãn; giữ lại tên phường | Che cả khi không có nhãn; dòng còn đáng ngờ được báo số dòng để người xem trước (`LOOK FIRST`) |
| Khối thông tin cá nhân đầu CV | Chỉ che các nhãn đã liệt kê | Che mọi dòng "Nhãn: giá trị", trừ nhãn về công việc |
| Tiêu chí chưa rõ | `exclude_and_renormalize` ở từng tiêu chí không có tác dụng; gõ sai tên không báo lỗi; trộn `zero` với `exclude` bị sai mẫu số | Chạy đúng; tên lạ bị từ chối |
| Quét lại output AI | Báo "đã che" nhưng thực tế không che | Che thật email, SĐT, link, số giấy tờ |
| Sau cuộc gọi sàng lọc | Câu trả lời không quay lại hồ sơ | `calls`: phiếu gọi, ẩn danh ghi chú, cập nhật tiêu chí còn thiếu, hiện điểm trước và sau, báo chỗ khác với CV |
| Độ tin cậy của thứ hạng (D2) | Chưa có cách đo | `blindtest`: so với xếp hạng mù của recruiter |
| Báo cáo tuyển dụng | Chờ 3.0 | `report`: phễu, time to fill, time to hire, cost per hire, tỷ lệ nhận offer, hiệu quả từng kênh, theo tháng. Không cần DB |
| Đăng tin | Một bản nháp LinkedIn | `jobpost`: một nội dung, năm bản cho từng kênh; yêu cầu nào không có trong JD thì bị chặn |
| Offer | Chỉ ghi quyết định | `offer`: so khung lương, thử việc, lương tối thiểu; ước tính thực nhận và chi phí công ty; duyệt đúng bản, lưu các vòng thương lượng; thư offer Word |
| Báo cáo | Excel, Word, PDF | Thêm một file HTML mở offline: tìm, lọc, bằng chứng từng tiêu chí, so sánh, thử trọng số, sáng / tối, in, xem trên điện thoại |
| Email và lịch cho ứng viên | Chưa có | `message`: nháp mời gọi, mời phỏng vấn, từ chối, offer và file lịch `.ics`. Tên thật do máy điền, Claude không thấy; người dùng tự gửi |
| Giao diện | Mỗi file một kiểu; Word và Excel còn mã tiếng Anh như `needs_review` | HTML, Excel, Word, PDF dùng chung một bảng màu và một bộ nhãn tiếng Việt / tiếng Anh |
| Rà soát 2026-12-30 | ZIP có mật khẩu làm dừng cả lượt; JD scan vẫn báo OK; người nhận offer rồi rút vẫn tính là đã tuyển; khoảng điểm không trừ phạt | Đã sửa, mỗi lỗi có một test |
| Công thức nháp `amberx-evidence` | Thưởng theo số năm; kỹ năng chỉ có hoặc không; ở xa chỉ mất 5 điểm | Chấm theo độ mạnh của bằng chứng, địa điểm thành cờ "Hỏi trước", xếp nhóm gọi. Chỉ để so sánh (`trial`), công thức mặc định không đổi |
| Khi file có lỗi | Một CV lỗi làm dừng cả lượt chấm | CV đó báo lỗi riêng, các CV khác vẫn có điểm; tiêu chí sai được giải thích rõ; báo cáo cũ hơn dữ liệu thì có cảnh báo |
| Học từ quyết định | Chưa có | `decide --why` và `outcome` ghi nhóm lý do, điểm từng tiêu chí, kết quả thử việc; `learn` chỉ ra chỗ điểm lệch với recruiter và đề xuất một thay đổi nhỏ khi đủ dữ liệu. Không tự áp dụng; mới thử trên dữ liệu giả lập |
| Đọc file đầu vào | Khung chữ trong Word bị dính chữ và lặp; file Notepad "Unicode" đọc ra ký tự rác; tên sai trong `candidates.csv` làm lọt tên thật | Đọc đúng khung chữ, CV chia cột bằng bảng, các kiểu lưu của Notepad và Excel; báo CV gửi trùng và tên không khớp. Kiểm tra JD không chặn nhầm câu "không phân biệt giới tính", bắt thêm "Tuổi: 22 - 35", "Tuyển 2 nữ", chữ không dấu |
| Kiểm thử | Làm tay | 123 test tự động trong `.claude/skills/amberx-screen/tests/` |

Lời ứng viên nói khi gọi mang nhãn `candidate_stated`. Tiêu chí cần chứng cứ thì bị giới hạn ở `evidence_inference_cap` (mặc định 70), và cuộc gọi không ghi đè điều CV đã nói rõ.

**Chưa làm:** chạy với recruiter thật (thử mù), NER cho tên người khác trong CV, ý kiến luật sư (D3). **Vẫn chưa dùng điểm với ứng viên thật trước khi xong D2 và D3.**
