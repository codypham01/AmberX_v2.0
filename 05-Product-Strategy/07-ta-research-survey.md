# 07 — Khảo sát nghiên cứu công việc TA

**Ngày:** 2026-12-11 · **Bản tiếng Anh:** [07-ta-research-survey_EN.md](07-ta-research-survey_EN.md) · **Script tạo Google Form:** [07-ta-research-survey.gs](07-ta-research-survey.gs)

## Mục đích

Kiểm chứng các giả định của [05 — nghiên cứu tự động hoá TA](05-ta-automation-research.md) và [06 — AmberX 2.0](06-amberx-2.0.md) bằng câu trả lời của người làm tuyển dụng thật: việc nào tốn thời gian, TA muốn máy làm tới đâu, tiêu chí nào quan trọng khi sàng lọc và chấm điểm, phỏng vấn đang chạy ra sao, và điều kiện để TA tin điểm do máy chấm.

## Cách tạo form

1. Mở <https://script.google.com>, chọn **New project**, dán toàn bộ file [07-ta-research-survey.gs](07-ta-research-survey.gs), lưu lại.
2. Chọn hàm `createSurvey`, bấm **Run**, cho phép các quyền Google hỏi (tạo form, tạo bảng tính câu trả lời).
3. Mở **Executions** hoặc **Logs** để lấy link gửi người trả lời, link chỉnh sửa và link bảng câu trả lời.
4. Mở link chỉnh sửa, xem lại một lượt và bấm **Send** để lấy link chia sẻ.

Mỗi lần chạy tạo một form mới, nên chỉ chạy một lần.

## Nguyên tắc

- Ẩn danh: form không thu email (`setCollectEmail(false)`), không hỏi tên, tên công ty hay thông tin liên lạc.
- Câu đầu tiên xin đồng ý; chọn "Không đồng ý" là kết thúc khảo sát.
- Không hỏi về ứng viên cụ thể. Câu về yêu cầu phân biệt đối xử có lựa chọn "Không muốn trả lời".
- Kết quả chỉ dùng ở dạng tổng hợp. Câu trả lời tự do có thể vô tình chứa tên: đọc và xoá trước khi phân tích hoặc chia sẻ.
- 25 câu, khoảng 6–8 phút. Câu tự do đều không bắt buộc.

## Câu hỏi

**Khảo sát: Công việc của TA và tiêu chí khi tìm nguồn, sàng lọc, chấm điểm và phỏng vấn**

> Khảo sát này tìm hiểu công việc hằng ngày của người làm tuyển dụng (TA) và các tiêu chí bạn dùng khi tìm nguồn, sàng lọc CV, chấm điểm và phỏng vấn. Kết quả dùng để thiết kế một công cụ hỗ trợ TA.
> 
> • Ẩn danh: form không thu email hay tên của bạn.
> • Không ghi tên ứng viên, tên công ty hay thông tin cá nhân của bất kỳ ai trong câu trả lời.
> • Kết quả chỉ được dùng ở dạng tổng hợp.
> • Thời gian: khoảng 6–8 phút. Câu không có dấu * có thể bỏ qua.

**0.** Bạn đồng ý tham gia khảo sát ẩn danh này và cho phép dùng câu trả lời ở dạng tổng hợp? *  (chọn một)
- Đồng ý
- Không đồng ý (kết thúc khảo sát)

### 1. Về bạn

_Thông tin chung, không định danh._

**1.** Vai trò hiện tại của bạn *  (chọn một, + "Khác")
- In-house TA / Recruiter
- TA Lead / TA Manager
- Agency / Headhunter
- HR Generalist / HRBP kiêm tuyển dụng
- Hiring manager

**2.** Số năm kinh nghiệm tuyển dụng *  (chọn một)
- Dưới 1 năm
- 1–3 năm
- 3–5 năm
- 5–10 năm
- Trên 10 năm

**3.** Ngành *  (chọn một, + "Khác")
- IT / phần mềm
- Ngân hàng / tài chính / bảo hiểm
- Sản xuất
- Bán lẻ / FMCG
- Năng lượng / tiện ích
- Tư vấn / dịch vụ chuyên nghiệp
- Logistics

**4.** Bạn quản lý ứng viên bằng gì? *  (chọn một, + "Khác")
- Excel / Google Sheets
- Email và thư mục
- Phần mềm ATS
- Không biết

### 2. Thời gian và công việc

**5.** Mỗi tuần bạn dành khoảng bao nhiêu thời gian cho từng việc? *  (bảng lưới)
- Hàng: Tìm nguồn ứng viên (sourcing); Đọc và sàng lọc CV; Gọi điện sàng lọc; Xếp lịch phỏng vấn; Phỏng vấn; Thu và tổng hợp feedback; Offer, đàm phán; Báo cáo, cập nhật số liệu; Liên lạc ứng viên (email, tin nhắn)
- Cột: Gần như không; Dưới 2 giờ; 2–5 giờ; 5–10 giờ; Trên 10 giờ

**6.** 3 việc bạn thấy tốn công hoặc phí thời gian nhất (tối đa 3) *  (chọn nhiều, tối đa 3)
- Tìm nguồn ứng viên (sourcing)
- Đọc và sàng lọc CV
- Gọi điện sàng lọc
- Xếp lịch phỏng vấn
- Phỏng vấn
- Thu và tổng hợp feedback
- Offer, đàm phán
- Báo cáo, cập nhật số liệu
- Liên lạc ứng viên (email, tin nhắn)

**7.** Bạn muốn máy hỗ trợ từng việc ở mức nào? *  (bảng lưới)
- Hàng: Tìm nguồn ứng viên (sourcing); Đọc và sàng lọc CV; Gọi điện sàng lọc; Xếp lịch phỏng vấn; Phỏng vấn; Thu và tổng hợp feedback; Offer, đàm phán; Báo cáo, cập nhật số liệu; Liên lạc ứng viên (email, tin nhắn)
- Cột: Giữ làm tay; Máy soạn nháp, tôi sửa; Máy làm, tôi duyệt; Máy làm hết

### 3. Tìm nguồn và nhận CV

**8.** Bạn dùng những kênh nào để có CV? *  (chọn nhiều, + "Khác")
- LinkedIn
- TopCV
- VietnamWorks
- ITviec
- CareerViet
- Nhóm Facebook / Zalo
- Giới thiệu nội bộ (referral)
- Headhunter / agency
- Trang tuyển dụng của công ty
- Kho ứng viên cũ
- Trường đại học, job fair

**9.** Kênh nào cho ứng viên chất lượng nhất? *  (chọn một, + "Khác")
- LinkedIn
- TopCV
- VietnamWorks
- ITviec
- CareerViet
- Nhóm Facebook / Zalo
- Giới thiệu nội bộ (referral)
- Headhunter / agency
- Trang tuyển dụng của công ty
- Kho ứng viên cũ
- Trường đại học, job fair

**10.** CV đến tay bạn ở dạng nào? *  (chọn nhiều)
- File PDF
- File Word
- Ảnh chụp / bản scan
- Hồ sơ trên job board hoặc LinkedIn (không có file)
- Nội dung trong email
- Danh sách Excel

### 4. Sàng lọc CV

**11.** Trung bình mỗi vị trí bạn nhận bao nhiêu CV? *  (chọn một)
- Dưới 20
- 20–50
- 50–100
- 100–300
- Trên 300

**12.** Ở vòng lọc đầu, bạn đọc một CV trong bao lâu? *  (chọn một)
- Dưới 30 giây
- 30 giây – 1 phút
- 1–3 phút
- 3–5 phút
- Trên 5 phút

**13.** Khi scan CV, bạn nhìn gì trước tiên? (tối đa 5) *  (chọn nhiều, tối đa 5)
- Chức danh hiện tại
- Số năm kinh nghiệm
- Các công ty đã làm
- Kỹ năng, công cụ
- Dự án cụ thể và kết quả
- Ngành
- Học vấn, trường
- Chứng chỉ
- Ngoại ngữ
- Địa điểm
- Thời gian làm ở mỗi nơi
- Mức lương mong muốn

**14.** Khi CV không nhắc tới một yêu cầu, bạn thường làm gì? *  (chọn một)
- Loại luôn
- Đánh giá thấp nhưng giữ lại
- Giữ lại và hỏi khi gọi sàng lọc
- Tuỳ vị trí

### 5. Tiêu chí chấm điểm

**15.** Mỗi yếu tố quan trọng thế nào khi bạn đánh giá CV? *  (bảng lưới)
- Hàng: Số năm kinh nghiệm liên quan; Kỹ năng chuyên môn; Kinh nghiệm cùng ngành; Dự án, kết quả đo được; Chứng chỉ; Bằng cấp, trường; Ngoại ngữ; Địa điểm sống / làm việc; Độ ổn định (thời gian ở mỗi nơi); Thương hiệu công ty cũ; Lương mong muốn; Thời gian có thể đi làm
- Cột: Không quan trọng; Ít; Trung bình; Quan trọng; Rất quan trọng

**16.** Bạn có dùng bảng tiêu chí (scorecard) có trọng số không? *  (chọn một)
- Không, đánh giá theo cảm nhận
- Có danh sách tiêu chí, không có trọng số
- Có tiêu chí và trọng số
- Có, chấm từng tiêu chí trong ATS

**17.** Nếu máy chấm điểm CV và giải thích từng tiêu chí bằng trích dẫn từ CV, bạn tin điểm đó đến mức nào? *  (thang 1–5)
- 1 = Không tin … 5 = Rất tin

**18.** Bạn cần những điều kiện nào để dùng điểm do máy chấm? *  (chọn nhiều)
- Thấy lý do ở từng tiêu chí
- Có trích dẫn nguyên văn từ CV
- Tự sửa được tiêu chí và trọng số
- Chạy lại ra cùng kết quả
- Máy không tự loại ứng viên
- CV được ẩn danh trước khi gửi AI
- Được công ty / pháp chế cho phép
- Tôi sẽ không dùng điểm do máy chấm

### 6. Phỏng vấn

**19.** Câu hỏi phỏng vấn được chuẩn bị thế nào? *  (chọn một)
- Mỗi người tự hỏi
- Có bộ câu hỏi gợi ý
- Bộ câu hỏi chuẩn cho mọi ứng viên cùng vị trí
- Câu hỏi chuẩn kèm thang chấm

**20.** Vấn đề lớn nhất ở khâu phỏng vấn (tối đa 3) *  (chọn nhiều, tối đa 3, + "Khác")
- Xếp lịch khó
- Đánh giá theo cảm tính
- Feedback chậm hoặc thiếu
- Người phỏng vấn không thống nhất
- Câu hỏi không liên quan hoặc nhạy cảm
- Ứng viên rút lui

### 7. Công bằng và dữ liệu

_Câu trả lời ẩn danh. Bạn có thể chọn "Không muốn trả lời"._

**21.** Bạn có từng nhận yêu cầu lọc ứng viên theo tuổi, giới tính, ngoại hình hoặc quê quán không? *  (chọn một)
- Chưa bao giờ
- Hiếm khi
- Thỉnh thoảng
- Thường xuyên
- Không muốn trả lời

**22.** Công ty bạn có quy định về việc đưa CV vào công cụ AI không? *  (chọn một)
- Có, cấm
- Có, chỉ cho phép công cụ được duyệt
- Không có quy định
- Không biết

### 8. Công cụ và mong muốn

**23.** Nếu có một công cụ hỗ trợ, 3 tính năng bạn cần nhất (tối đa 3) *  (chọn nhiều, tối đa 3)
- Chấm và xếp hạng CV có giải thích
- Ẩn danh CV
- Kiểm tra JD
- Câu hỏi sàng lọc theo từng ứng viên
- Bộ câu hỏi phỏng vấn
- Tổng hợp feedback phỏng vấn
- Báo cáo tuyển dụng (funnel, nguồn, vùng)
- Xếp lịch phỏng vấn
- Soạn thư cho ứng viên

**24.** Điều gì khiến bạn KHÔNG dùng một công cụ như vậy?  (trả lời tự do)

_* = bắt buộc trả lời._
