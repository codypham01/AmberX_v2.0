# Phát hiện sau lần chạy thử REQ-2026-001 (dữ liệu giả lập)

> Bản tiếng Anh: [REQ-2026-001_findings_EN.md](REQ-2026-001_findings_EN.md). Hai bản có cùng nội dung.

Báo cáo chấm điểm: [REQ-2026-001_bao-cao-cham-diem.md](REQ-2026-001_bao-cao-cham-diem.md). Engine chạy đúng công thức trong `02-BA-Specification/03`, và cả 5 ứng viên đều qua các bất biến T-1, T-2, T-3, T-4, T-7. Các vấn đề dưới đây nằm ở **thiết kế công thức trong spec**, không phải lỗi code.

## Cần quyết định trước khi chạy dữ liệu thật

| # | Phát hiện | Ví dụ trong lần chạy | Gợi ý |
|---|---|---|---|
| 1 | **Độ phủ bằng chứng (Evidence Coverage) không phát hiện được CV mỏng.** Tiêu chí `unknown` bị loại khỏi mẫu số, nên CV càng thiếu thông tin thì coverage càng dễ đạt 100%. | CAND-004 (6/7 tiêu chí không có dữ liệu) vẫn có coverage **100%**. | Hiển thị thêm "x/7 tiêu chí có dữ liệu" bên cạnh coverage, hoặc tính coverage trên tổng số tiêu chí. |
| 2 | **Độ tin cậy (Confidence) quá cao với CV mỏng.** `evidence_directness` = 1/1 kéo điểm lên. | CAND-004 đạt 63, mức **Trung bình**, dù gần như trống. | Thêm luật sàn: nếu `field_completeness` < 0,5 thì level = Thấp. |
| 3 | **Giá trị trung tính 50 cho mục `unknown` cộng điểm "miễn phí".** | CAND-004 được 35/70 điểm từ các mục trống, tổng 65, gần bằng CAND-005 (67,39) là người có chuyên môn rất sát JD. | Giữ 50 nhưng tách riêng phần điểm "chưa xác minh" trên giao diện, hoặc dùng `exclude_and_renormalize` cho một số tiêu chí. |
| 4 | **Điểm bị bão hoà ở 100.** `matched` = 100 nên không phân biệt được 9 năm với 5 năm kinh nghiệm. Spec cũng tự mâu thuẫn: bảng §4.1 ghi `matched` = 100, nhưng ví dụ §7 lại dùng 93 và 92. | CAND-001 = **100/100**. Nếu có nhiều người cùng đạt 100 thì chỉ còn tie-break để phân biệt. | Định nghĩa thang 80–100 cho `matched` theo mức vượt ngưỡng, và sửa spec cho thống nhất. |
| 5 | **Spec chưa có công thức cho `partially_matched`.** Spec chỉ ghi "40–80, do stage tính". | Pilot tự đặt `40 + 40 × tỉ lệ` (tỉ lệ = số năm / ngưỡng, hoặc số kỹ năng khớp / tổng), mặc định 60 cho các tiêu chí còn lại. | Chốt công thức cho từng `metric_type` và ghi vào spec 03. |
| 6 | **Phạt cố định 15% quá nặng so với mức thiếu hụt.** | CAND-005 chỉ thiếu 0,6 năm SAP nhưng bị phạt 79,28 → 67,39, tụt xuống dưới CAND-002 (người chưa có full-cycle). Recruiter thật nhiều khả năng xếp CAND-005 cao hơn. | Phạt theo mức thiếu (ví dụ 3% cho mỗi 0,2 năm thiếu), hoặc đổi luật này thành `warning_only`. **Đây đúng là loại sai lệch mà bộ dữ liệu tham chiếu có xếp hạng tay sẽ bắt được.** |
| 7 | **Địa điểm chỉ chiếm 5% dù có thể là yếu tố loại.** | CAND-005 không chuyển vào TP.HCM chỉ mất 5 điểm. | Nếu JD bắt buộc lên văn phòng, nên là `mandatory_rule` thay vì chỉ là một tiêu chí có trọng số. |
| 8 | **Luật `hard_reject` chấp nhận lời tự khai một câu.** | CAND-004 được tính "Đạt S/4HANA" chỉ nhờ câu "Da lam S/4HANA". | Với luật `hard_reject`, yêu cầu bằng chứng có ngữ cảnh (dự án, năm); nếu không có thì coi là `unknown` → cảnh báo. |

## Quyền riêng tư

| # | Phát hiện | Gợi ý |
|---|---|---|
| 9 | **Năm tốt nghiệp vẫn còn trong bản gửi AI và suy ra được tuổi** (ví dụ "2012", "2017"). Spec che ngày sinh nhưng không che năm tốt nghiệp. | Thêm quy tắc khái quát hoá năm tốt nghiệp vào spec 06, hoặc bỏ năm và chỉ giữ bằng cấp. |
| 10 | Privacy Gate hiện chỉ dùng regex, chưa phát hiện được tên người xuất hiện ở dạng khác (không dấu, viết tắt) hay tên người tham chiếu. | Bổ sung NER khi chạy dữ liệu thật; tạm thời recruiter xem trước bản ẩn danh. |

## Những gì hoạt động đúng như spec

- **Grounding (V4):** bắt được một trích dẫn do "AI" bịa ở CAND-004. Trích dẫn bị loại, tiêu chí bị hạ xuống `unknown`, đúng SPEC-EXPL-004.
- **Loại cứng không ẩn ứng viên:** CAND-003 vẫn hiển thị đầy đủ, xếp cuối và có lý do (SPEC-SCORE-002).
- **Tách điểm khỏi AI:** output AI không chứa trường điểm; chạy lại cho kết quả giống hệt (T-3); đổi ngưỡng band không làm đổi điểm (T-7).
- **Quét PII cả output:** không có tên, email hay số điện thoại nào lọt ra các thư mục 02, 04, 06, 07.

## Giới hạn của lần chạy này

- Output Claude do người làm pilot tự viết theo schema, **chưa gọi Claude thật**. Bước tiếp theo là chạy cùng 5 CV này qua Claude API (hoặc Claude trong folder), rồi so với output giả lập.
- Dữ liệu parser (số năm, địa điểm) cũng được nhập tay.
- Chưa chạy kiểm thử cặp ứng viên giống hệt chuyên môn nhưng khác danh tính (T-6). Engine không đọc dữ liệu danh tính nên về nguyên tắc sẽ đạt, nhưng chưa đo.

## Lần chạy lại bằng skill `amberx-screen` (2026-12-10)

Cùng 5 CV giả lập, cùng `requisition.json`, nhưng chạy qua [skill](../../.claude/skills/amberx-screen/SKILL.md) thay vì làm tay. Trước khi chạy, CV được đổi sang nhiều định dạng: DOCX có tên ở header, PDF không có nhãn tên, PDF chỉ có tên trong `candidates.csv`, TXT và MD. Claude rút profile và viết đánh giá chỉ từ bản đã ẩn danh. Thư mục chạy nằm trong `runs/`, không commit.

**Lần chạy bắt được 4 lỗi trong engine. Cả 4 đã sửa trước khi chốt kết quả:**

| # | Lỗi | Hậu quả nếu không sửa |
|---|---|---|
| 11 | Text từ PDF lưu chữ có dấu ở dạng Unicode khác (NFD) với trích dẫn (NFC) | Trích dẫn đúng nguyên văn vẫn bị V4 loại, tiêu chí bị hạ xuống `unknown` và điểm bị sai |
| 12 | Trong PDF, tiêu đề mục không viết hoa nên mục Học vấn không được đóng | Năm của chứng chỉ, và có thể cả mốc thời gian làm việc, bị che nhầm thành `[YEAR]` |
| 13 | Dòng "CURRICULUM VITAE" bị đoán là tên người | Tên thật (dạng không dấu, ở dòng chữ ký) **lọt vào bản gửi AI**, và Privacy Gate vẫn cho qua |
| 14 | Ký tự soft hyphen (U+00AD) thay cho dấu gạch | Trích dẫn khó khớp |

Sau khi sửa, một CV không xác định được tên sẽ bị chặn (`full_name_unverified`), còn dòng chữ ký thì bị xoá. Phép quét độc lập trên các thư mục 02, 04, 06, 07 không tìm thấy tên (có dấu, không dấu, đảo thứ tự), email hay metadata nào bị lọt. Các ca bị chặn đúng: requisition chưa duyệt, tổng trọng số khác 100, tiêu chí theo tuổi, output AI chứa tên thật, trích dẫn bịa, có trường điểm.

**So với output viết tay:**

| Ứng viên (mã pilot) | Viết tay | Qua skill | Vì sao khác |
|---|---:|---:|---|
| CAND-001 | 100 | 100 | — |
| CAND-002 | 79,0 | 79,0 | — |
| CAND-005 | 67,39 | 67,39 | — |
| **CAND-004** (CV mỏng) | 65,0 | **68,0** | Kỹ năng được chấm "đạt một phần" theo từ khoá thật, thay cho trích dẫn bịa bị loại. Luật S/4HANA thành `unknown` (theo gợi ý ở phát hiện #8) nên chỉ là cảnh báo, không bị chặn trần |
| CAND-003 | 58,55 | 59 | Bị chặn trần loại cứng, như cũ |

| # | Phát hiện mới | Gợi ý |
|---|---|---|
| 15 | **CV gần như trống giờ xếp trên một chuyên gia thật** (68,0 so với 67,39). Áp dụng gợi ý #8 mà chưa sửa #2/#3 làm vấn đề nặng hơn: khi bằng chứng là `unknown`, luật hard_reject chỉ còn là cảnh báo | Quyết định #2, #3 và #8 **cùng lúc**, ví dụ: `unknown` ở luật `hard_reject` thì chặn trần ở mức "cần xem xét" |

**Giới hạn:** người đóng vai Claude trong lần này đã đọc CV gốc và output viết tay trước đó, trong cùng phiên làm việc. Vì vậy đây không phải phép thử mù. Cần chạy lại trong một phiên Claude mới, chỉ đưa skill và thư mục chạy, rồi mới so được chất lượng đánh giá.

## Quyết định công thức (2026-12-17)

Các phát hiện #1–#8 và #15 được giải quyết bằng **công thức mặc định** `amberx-default@1` ([scoring/](../../.claude/skills/amberx-screen/scoring/README.md)). Mỗi người dùng xác nhận công thức này lần đầu dùng, hoặc trả lời bộ câu hỏi và lưu công thức riêng. Pilot giờ chấm theo bản chụp trong `03-config/formula.json`.

| # | Quyết định |
|---|---|
| #1, #2 | Hiện "x/y tiêu chí có dữ liệu". CV có dữ liệu dưới 50% số tiêu chí hoặc dưới 50% trọng số: gắn **Cần xem xét**, độ tin cậy Thấp, điểm không bị trừ |
| #3 | Giữ 50 cho tiêu chí chưa rõ, hiện thêm khoảng điểm (mọi tiêu chí chưa rõ = 0 đến = 100) |
| #4 | Kinh nghiệm đạt: 80 khi vừa đạt ngưỡng, cộng tới 20 khi gấp đôi ngưỡng |
| #5 | Đạt một phần: 40 + 40 × tỉ lệ đạt |
| #6 | **Bỏ phạt trừ điểm** trong công thức mặc định: luật trừ điểm chỉ còn là cảnh báo, vì tiêu chí liên quan đã bị chấm thấp hơn |
| #7 | Hướng dẫn: nếu JD bắt buộc lên văn phòng thì địa điểm là luật bắt buộc |
| #8, #15 | Luật loại cứng chưa xác minh được (ví dụ một câu tự khai): gắn **Cần xem xét**, câu hỏi đưa vào phiếu gọi sàng lọc |

**Kết quả chạy lại** (cùng output phân tích, chỉ đổi công thức):

| Ứng viên | Công thức cũ (`spec03-v1`) | Công thức mặc định mới | Ghi chú |
|---|---:|---:|---|
| CAND-001 | #1 · 100 | #1 · 99,28 | Không còn bão hoà ở 100 |
| CAND-005 | #3 · 67,39 | **#2 · 79,28** | Không bị phạt 15% vì thiếu 0,6 năm; vượt CAND-002 |
| CAND-002 | #2 · 79,0 | #3 · 75,24 (70,24–80,24) | Kinh nghiệm vừa qua ngưỡng nên 87 thay vì 100 |
| CAND-004 | #4 · 65,0 | #4 · 63,8 (28,8–98,8) · **Cần xem xét** | 1/7 tiêu chí có dữ liệu, độ tin cậy Thấp |
| CAND-003 | #5 · 58,55 | #5 · 59 | Vẫn bị chặn trần loại cứng |

Chạy pilot với `--formula spec03-v1` cho lại đúng các số cũ (đã kiểm tra trên bản sao). Các con số của công thức mặc định là giá trị khởi đầu, **chưa** được đối chiếu với cách recruiter thật xếp hạng (phép thử mù D2).
