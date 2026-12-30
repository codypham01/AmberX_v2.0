# Công thức chấm điểm

Thư mục này giữ các công thức chấm điểm có sẵn của AmberX. Mỗi người dùng chấm theo **công thức của riêng họ**: lần đầu, AmberX trình bày công thức mặc định; người dùng đồng ý thì dùng nó, không đồng ý thì AmberX hỏi theo [questionnaire.md](questionnaire.md) và lưu công thức mới cho người đó.

| File | Là gì |
|---|---|
| `default.json` | Công thức mặc định (`amberx-default`). Dựa trên phát hiện pilot #1–#8, #15 và khảo sát TA ([05-Product-Strategy/08](../../../../05-Product-Strategy/08-ta-survey-results.md)) |
| `amberx-evidence.json` | **Bản nháp** (`amberx-evidence`): chấm theo độ mạnh của bằng chứng, tách địa điểm khỏi điểm, xếp nhóm gọi. Chưa kiểm chứng với recruiter; thử bằng `A trial $RUN amberx-evidence`, không tự đặt làm công thức đang dùng |
| `spec03-v1.json` | Công thức cũ trước 2026-12-17. Chỉ để so sánh và chạy lại pilot; không đề xuất cho người dùng |
| `questionnaire.md` | Bộ câu hỏi khai thác công thức người dùng muốn, viết cho Claude (mỗi câu trả lời ghi vào tham số nào) |
| `phieu-cau-hoi-recruiter.md` | Cùng bộ câu hỏi, bản dành cho recruiter: chỉ có câu hỏi và ô đánh dấu, để gửi hoặc in ra cho họ tự điền |

## Quy trình

1. **Lần đầu** (chưa có `formula.confirmed_at` trong `amberx.local.json`): chạy `A formula show`, đọc cho người dùng **cả hai phần**, phần khoá cứng và phần đổi được. Hỏi họ có đồng ý không.
2. **Đồng ý:** `A formula accept`. Lệnh ghi công thức đang dùng, phiên bản và ngày xác nhận vào `amberx.local.json`.
3. **Không đồng ý:** hỏi theo [questionnaire.md](questionnaire.md), chỉ những phần họ muốn đổi. Nếu họ muốn tự điền, đưa họ [phieu-cau-hoi-recruiter.md](phieu-cau-hoi-recruiter.md) rồi chuyển câu trả lời theo questionnaire.md (cùng số câu). Viết file JSON theo bảng tham số bên dưới, đọc lại cho họ bằng lời, chờ họ duyệt, rồi `A formula save <file>`. Lệnh kiểm tra file, lưu thành phiên bản mới trong `amberx.local/formulas/` (git-ignored) và đặt làm công thức đang dùng. Sau đó chạy `A formula show` và `A formula accept` để người dùng xác nhận bản đã lưu.
4. **Mỗi lần duyệt tiêu chí (Gate 1)**: nhắc tên và phiên bản công thức đang dùng. `score` chép công thức đó vào `03-config/formula.json` của run, nên chấm lại run cũ luôn ra cùng kết quả, kể cả khi người dùng đổi công thức sau đó.
5. **Đổi về mặc định:** `A formula use amberx-default`, rồi `A formula accept`.

`score` từ chối chạy khi người dùng chưa xác nhận công thức nào.

## Phần khoá cứng

Người dùng **không đổi được**, nhưng vẫn phải được đọc và xác nhận đã biết:

1. Máy không tự loại ứng viên. Ứng viên luôn hiện trong báo cáo, kèm lý do; người dùng quyết định.
2. Không chấm theo tuổi, giới tính, ngoại hình, quê quán, hôn nhân, tôn giáo, dân tộc, sức khoẻ hay thuộc tính được bảo vệ khác.
3. Mỗi tiêu chí phải có trích dẫn nguyên văn từ CV, hoặc ghi rõ là chưa có thông tin. Trích dẫn không có trong CV bị loại.
4. CV được ẩn danh trước khi gửi AI. Claude không trả điểm; engine tính mọi con số.
5. Điểm tổng là tổng có trọng số; tổng trọng số bằng 100.

## Tham số đổi được

| Tham số | Mặc định | Ý nghĩa | Giá trị cho phép |
|---|---|---|---|
| `unknown.policy` | `neutral` | Tiêu chí không có thông tin tính thế nào | `neutral` (tính `neutral_value`), `zero` (tính 0), `exclude` (bỏ khỏi phép tính, chia lại theo trọng số còn lại) |
| `unknown.neutral_value` | 50 | Điểm cho tiêu chí trống khi `policy = neutral` | 0–100 |
| `unknown.show_range` | `true` | Hiện khoảng điểm: thấp nhất (mọi tiêu chí trống = 0) đến cao nhất (= 100) | `true` / `false` |
| `matched.experience_scale` | `above_threshold` | Tiêu chí kinh nghiệm đạt thì có phân biệt người vượt ngưỡng nhiều không | `above_threshold`, `flat` (đạt = `base`) |
| `matched.base` | 80 | Điểm khi vừa đạt ngưỡng | 50–100 |
| `matched.max_bonus` | 20 | Điểm cộng tối đa khi vượt ngưỡng; `base + max_bonus` ≤ 100 | 0–50 |
| `matched.full_bonus_at_excess_ratio` | 1.0 | Vượt ngưỡng bao nhiêu thì được đủ điểm cộng. 1.0 = gấp đôi ngưỡng (5 năm → 10 năm) | 0.1–5 |
| `partial.min`, `partial.max` | 40, 80 | Khoảng điểm cho "đạt một phần": `min + (max − min) × tỉ lệ đạt` | 0 ≤ min < max ≤ 100 |
| `thin_cv.enabled` | `true` | Bật luật CV mỏng | `true` / `false` |
| `thin_cv.min_known_criteria_pct` | 50 | Dưới tỉ lệ tiêu chí có dữ liệu này thì là CV mỏng | 0–100 |
| `thin_cv.min_known_weight_pct` | 50 | Dưới tỉ lệ trọng số có dữ liệu này thì là CV mỏng | 0–100 |
| `unknown_hard_rule` | `needs_review` | Luật bắt buộc (`hard_reject`) chưa xác minh được thì sao | `needs_review` (gắn "Cần xem xét"), `warning` (chỉ cảnh báo) |
| `score_penalty.enabled` | `false` | Cho phép luật kiểu trừ điểm (`score_penalty`) | `true` / `false`. Khi `false`, luật trừ điểm chỉ còn là cảnh báo |
| `needs_review_ranked_after_verified` | `true` | Ứng viên "Cần xem xét" xếp sau người đã đủ thông tin | `true` / `false` |

Ba khối không bắt buộc. Công thức không có khối nào thì chấm như trước; đã có thì phải đủ các trường:

| Tham số | Trong `amberx-evidence` | Ý nghĩa |
|---|---|---|
| `evidence.mentioned`, `.dated`, `.owned`, `.proven` | 50, 70, 85, 100 | Điểm cho từng mức bằng chứng của mỗi kỹ năng và mỗi loại kinh nghiệm yêu cầu, tăng dần. Mức do Claude ghi kèm trích dẫn ([analysis-contract.md](../references/analysis-contract.md)). Có khối này thì không còn thưởng theo số năm |
| `logistics_separate` | `true` | Địa điểm không tính vào điểm, hiện thành cờ "Hỏi trước"; trọng số còn lại chia lại cho đủ 100 |
| `groups.call_first_min`, `groups.backup_min` | 70, 50 | Xếp nhóm Gọi trước / Gọi để hỏi rõ / Dự phòng / Chưa phù hợp. Không ai bị loại khỏi báo cáo |

Ngưỡng band (Xuất sắc, Mạnh, Tốt, Trung bình), trọng số và luật bắt buộc vẫn đặt theo từng vị trí trong `requisition.json` ở Gate 1, không nằm trong công thức.

### "Cần xem xét" nghĩa là gì

Ứng viên được gắn **Cần xem xét** khi CV mỏng (dưới ngưỡng `thin_cv`) hoặc một luật bắt buộc chưa xác minh được. Điểm **không bị trừ** (SPEC-SCORE-006): báo cáo vẫn hiện điểm và khoảng điểm, kèm lý do. Độ tin cậy của CV mỏng luôn là Thấp. Các câu cần hỏi nằm trong phiếu gọi sàng lọc.

## Định dạng file công thức người dùng

Giống `default.json`, với:
- `formula_id`: chữ thường, số và `-`, không trùng `amberx-default`, `amberx-evidence` hay `spec03-v1`. Không đặt tên thật của người dùng vào; dùng nhãn như `my-formula`.
- `version`: `formula save` tự tăng; không cần điền.
- `based_on`: `amberx-default@1` nếu sửa từ mặc định.
- Không thêm trường nào ngoài bảng tham số trên. `formula save` từ chối trường lạ.

## Đề xuất từ `learn`

`learn` có thể ghi một công thức đề xuất vào `runs/learning/de-xuat_….json`. Đó chỉ là file để đọc: công thức đang dùng không đổi cho tới khi người dùng đồng ý, rồi mới chạy `formula save` và `formula accept` như trên. Mỗi đề xuất chỉ đổi một bước nhỏ, không bao giờ đụng tới phần khoá cứng, tiêu chí hay trọng số.
