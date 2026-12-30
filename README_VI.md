# AmberX 2.0

**Trợ lý tuyển dụng chạy trong Claude Code: đọc CV đã ẩn danh, chấm điểm có trích dẫn, và soạn sẵn các việc từ JD đến offer.**
Recruiter duyệt tiêu chí và ra mọi quyết định. AmberX không tự loại ai, không tự gửi hay đăng gì.

[English](README.md) · [Cài đặt](.claude/skills/amberx-screen/INSTALL.md) · [2.0 có gì](05-Product-Strategy/06-amberx-2.0.md) · [Toàn bộ quy trình](.claude/skills/amberx-screen/SKILL.md)

> [!IMPORTANT]
> Mới chạy trên dữ liệu giả lập. Chưa dùng với ứng viên thật trước khi có thử mù với recruiter và ý kiến luật sư.

## Bắt đầu

```
git clone https://github.com/codypham01/AmberX_v2.0.git
cd AmberX_v2.0
pip install -r .claude/skills/amberx-screen/requirements.txt
python -I .claude/skills/amberx-screen/scripts/amberx.py setup
```

Mở thư mục này trong Claude Code rồi nói việc cần làm, ví dụ "chấm điểm CV cho vị trí Senior SAP Consultant". Claude chạy các lệnh và dừng lại hỏi ở những chỗ cần bạn duyệt.

## Làm được gì

| Bước | Bạn nói | Kết quả |
|---|---|---|
| Mở vị trí | "intake với hiring manager", "kiểm tra JD này" | Bộ câu hỏi intake, cảnh báo chữ phân biệt đối xử và thông tin thiếu |
| Đăng tin | "soạn tin tuyển" | Năm bản: LinkedIn, job board, mạng xã hội, giới thiệu nội bộ, trang tuyển dụng |
| Sàng lọc | "chấm điểm CV" | CV được ẩn danh, chấm theo tiêu chí bạn duyệt, mỗi điểm có trích dẫn |
| Xem kết quả | "xuất báo cáo" | Trang HTML mở offline, Excel, Word, PDF, CSV |
| Gọi sàng lọc | "chuẩn bị phiếu gọi" | Câu hỏi cho từng người; ghi chú cuộc gọi được đưa lại vào điểm |
| Phỏng vấn | "bộ câu hỏi phỏng vấn" | Câu hỏi theo tiêu chí, phiếu chấm, mẫu debrief |
| Offer | "soạn offer" | So khung lương và luật, ước tính thực nhận, thư offer Word |
| Liên hệ | "soạn thư mời phỏng vấn" | Bản nháp email và file lịch để bạn tự gửi |
| Báo cáo | "báo cáo tuyển dụng", "chi phí tuyển" | Phễu, thời gian tuyển, chi phí mỗi người, hiệu quả từng kênh |
| Học từ quyết định | "điểm có khớp với quyết định của mình không?" | Chỗ điểm lệch với bạn; khi đủ dữ liệu thì đề xuất một thay đổi nhỏ cho công thức để bạn duyệt |

## Nguyên tắc

- **Riêng tư:** tên, liên hệ và thông tin nhạy cảm được che trước khi Claude đọc. Báo cáo chỉ có mã `CAND-…`.
- **Có bằng chứng:** nhận xét phải kèm câu trích nguyên văn từ CV. Không tìm thấy câu đó thì tiêu chí thành "chưa rõ".
- **Điểm do công thức tính**, không phải do Claude cho. Cùng đầu vào thì cùng kết quả.
- **Con người quyết định:** tiêu chí, công thức, offer và quyết định đều cần bạn duyệt và được ghi lại.

## Trong repo

| Thư mục | Nội dung |
|---|---|
| [`.claude/skills/amberx-screen`](.claude/skills/amberx-screen/SKILL.md) | Phần chạy được: quy trình, code, công thức, test |
| [`01-User-Requirements`](01-User-Requirements) · [`02-BA-Specification`](02-BA-Specification) · [`03-Workflows`](03-Workflows) | Yêu cầu, đặc tả và quy trình của sản phẩm |
| [`04-User-Guide`](04-User-Guide) | Hướng dẫn sử dụng theo vai trò |
| [`05-Product-Strategy`](05-Product-Strategy/README.md) | Vì sao chọn phạm vi này, các nghiên cứu và khảo sát |
| [`06-Database-Reference`](06-Database-Reference/README.md) | So sánh các lựa chọn database cho giai đoạn sau |
| [`07-Pilot-Test-Run`](07-Pilot-Test-Run/README_VI.md) | Một lượt chạy đầy đủ trên dữ liệu giả lập |

Dữ liệu chạy thật nằm trong `runs/`, không đưa lên Git.
