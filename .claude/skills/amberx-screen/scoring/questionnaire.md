# Bộ câu hỏi: công thức chấm điểm bạn muốn

Dùng khi người dùng **không đồng ý** với công thức mặc định. Chỉ hỏi những phần họ muốn đổi: nếu họ nói "chỉ phần CV thiếu thông tin là không ổn" thì chỉ hỏi phần 1 và 4. Hỏi bằng tình huống, không hỏi tên tham số. Ghi câu trả lời theo cột "Ghi vào".

Không hỏi gì về phần khoá cứng ([README.md](README.md) § Phần khoá cứng). Nếu người dùng muốn đổi phần đó, ví dụ "cho máy tự loại người không đạt", giải thích vì sao không được (luật về AI rủi ro cao và quyết định tự động, xem [05-Product-Strategy/05 §3](../../../../05-Product-Strategy/05-ta-automation-research.md)) và ghi ý kiến của họ vào phần ghi chú.

Nếu người dùng đã tự điền [phieu-cau-hoi-recruiter.md](phieu-cau-hoi-recruiter.md), các câu có cùng số với file này: chuyển từng câu trả lời theo cột "Ghi vào", bỏ qua phần họ không đánh dấu. Câu nào họ trả lời không rõ thì hỏi lại, đừng đoán.

Tình huống mẫu dùng chung: *Vị trí cần 5 năm kinh nghiệm SAP. Có 7 tiêu chí: kinh nghiệm 30%, kỹ năng 30%, ngành 15%, chứng chỉ 10%, học vấn, ngoại ngữ, địa điểm mỗi mục 5%.*

## Phần 1. CV không nhắc tới một tiêu chí

**1.1** CV không ghi gì về chứng chỉ. Bạn muốn tính tiêu chí đó thế nào?
- a) Như "chưa biết": cho điểm giữa, chờ hỏi khi gọi sàng lọc *(mặc định)*
- b) Như "không có": 0 điểm
- c) Bỏ tiêu chí đó ra, chấm trên các tiêu chí còn lại

| Trả lời | Ghi vào |
|---|---|
| a | `unknown.policy = "neutral"` |
| b | `unknown.policy = "zero"` |
| c | `unknown.policy = "exclude"` |

**1.2** *(chỉ khi chọn a)* "Điểm giữa" là bao nhiêu trên 100? Mặc định 50. Thấp hơn thì nghiêng về nghi ngờ, cao hơn thì nghiêng về tin tưởng. → `unknown.neutral_value`

**1.3** Bạn có muốn thấy khoảng điểm, ví dụ "68 (35–100)", để biết điểm còn chưa chắc tới đâu không? *(mặc định: có)* → `unknown.show_range`

## Phần 2. Người vượt yêu cầu

**2.1** Người 9 năm và người 5 năm kinh nghiệm, cả hai đều đạt yêu cầu 5 năm. Bạn muốn:
- a) Người 9 năm cao điểm hơn *(mặc định)*
- b) Bằng điểm nhau, vì đạt là đạt

| Trả lời | Ghi vào |
|---|---|
| a | `matched.experience_scale = "above_threshold"` |
| b | `matched.experience_scale = "flat"`, hỏi tiếp: vừa đạt thì được bao nhiêu điểm (thường 100) → `matched.base`, `matched.max_bonus = 0` |

**2.2** *(chỉ khi chọn a)* Vừa đủ 5 năm thì được bao nhiêu trên 100? Mặc định 80. → `matched.base`. Phần còn lại tới 100 là điểm cộng tối đa → `matched.max_bonus = 100 − base`.

**2.3** *(chỉ khi chọn a)* Bao nhiêu năm thì được điểm tối đa?
- a) Gấp đôi yêu cầu, 10 năm *(mặc định)* → `matched.full_bonus_at_excess_ratio = 1.0`
- b) Thêm một nửa, 7,5 năm → `0.5`
- c) Con số khác: N năm → `(N − 5) / 5`

Lưu ý cho người dùng: vượt quá nhiều đôi khi là dấu hiệu quá tầm vị trí (lương, độ gắn bó). AmberX không trừ điểm cho việc đó; nếu cần, đó là một câu hỏi khi gọi sàng lọc.

## Phần 3. Đạt một phần

**3.1** Yêu cầu 4 kỹ năng, ứng viên có 2. Bạn cho tiêu chí kỹ năng bao nhiêu trên 100?
- Mặc định là 60: thang "đạt một phần" chạy từ 40 (gần như không đạt) tới 80 (gần đủ).
- Nếu họ trả lời một con số X cho 2/4, ghi `partial.min` và `partial.max` sao cho `min + (max − min) × 0.5 = X`. Hỏi thêm: "có 1/4 thì bao nhiêu?" để chốt cả hai đầu.
- Phiếu recruiter hỏi cả 1/4, 2/4 và 3/4 (giá trị A, B, C). Lấy `bước = (C − A) ÷ 0.5`, `partial.min = A − bước × 0.25`, `partial.max = partial.min + bước`. Nếu B lệch xa `(A + C) ÷ 2`, nói với người dùng rằng engine chấm theo đường thẳng, rồi hỏi họ ưu tiên giữ con số nào. Kết quả phải thoả 0 ≤ min < max ≤ 100.

## Phần 4. CV quá ít thông tin

**4.1** Một CV chỉ có hai dòng: "8 năm SAP, đã làm S/4HANA". Bạn muốn AmberX:
- a) Vẫn chấm, nhưng gắn "Cần xem xét" và xếp sau người đã đủ thông tin *(mặc định)*
- b) Vẫn chấm, gắn "Cần xem xét" nhưng xếp theo điểm như mọi người
- c) Không gắn gì, chấm như bình thường

| Trả lời | Ghi vào |
|---|---|
| a | `thin_cv.enabled = true`, `needs_review_ranked_after_verified = true` |
| b | `thin_cv.enabled = true`, `needs_review_ranked_after_verified = false` |
| c | `thin_cv.enabled = false` |

**4.2** *(chỉ khi chọn a hoặc b)* Từ mức nào thì coi là "quá ít"? Mặc định: dưới một nửa số tiêu chí có thông tin, **hoặc** các tiêu chí có thông tin chiếm dưới một nửa tổng trọng số. → `thin_cv.min_known_criteria_pct`, `thin_cv.min_known_weight_pct`

## Phần 5. Yêu cầu bắt buộc

**5.1** JD bắt buộc có S/4HANA. CV chỉ ghi một câu "đã làm S/4HANA", không có dự án hay năm. Bạn muốn:
- a) Coi là chưa xác minh: gắn "Cần xem xét", đưa vào câu hỏi gọi sàng lọc *(mặc định)*
- b) Chỉ cảnh báo, không gắn gì

| Trả lời | Ghi vào |
|---|---|
| a | `unknown_hard_rule = "needs_review"` |
| b | `unknown_hard_rule = "warning"` |

**5.2** Yêu cầu 5 năm, ứng viên có 4,4 năm. Ngoài việc tiêu chí kinh nghiệm đã được chấm thấp hơn, bạn có muốn **trừ thêm** một phần trăm điểm tổng không?
- a) Không, chấm tiêu chí thấp hơn là đủ *(mặc định)* → `score_penalty.enabled = false`
- b) Có → `score_penalty.enabled = true`. Mức trừ đặt theo từng luật ở Gate 1 (`penalty_pct` trong `requisition.json`), không nằm trong công thức. Nhắc người dùng: trừ cố định thì thiếu ít hay thiếu nhiều đều bị trừ như nhau (phát hiện pilot #6).

## Sau khi hỏi xong

1. Viết file JSON theo [README.md](README.md) § Định dạng, với `based_on = "amberx-default@1"`.
2. Đọc lại cho người dùng **bằng lời**, mỗi thay đổi so với mặc định một dòng, kèm ví dụ tình huống mẫu: "CV không ghi chứng chỉ → 0 điểm thay vì 50".
3. Chờ họ duyệt. Sửa đến khi họ đồng ý.
4. `A formula save <file>`, rồi `A formula show` và `A formula accept`.
