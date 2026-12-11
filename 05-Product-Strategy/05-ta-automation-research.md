# 05 — Nghiên cứu: tự động hoá toàn bộ công việc TA tới đâu

> Bản tiếng Anh: [05-ta-automation-research_EN.md](05-ta-automation-research_EN.md). Hai bản có cùng nội dung; sửa bản này thì sửa bản kia trong cùng lần.
>
> **Đây không phải tư vấn pháp lý.** Phần pháp lý tóm tắt các phân tích công khai tính tới 2026-12-10; cần luật sư xác nhận trước khi dùng dữ liệu ứng viên thật.

## 1. Câu hỏi

Sau khi rà lại repo (2026-12-10), AmberX chưa phải là một tool hay skill tự động hoá hoàn toàn. Code chạy được chỉ có `anonymize.py` và `score.py`. Bước Claude đánh giá CV, bước parser và bước đọc JD trong pilot đều làm tay. Tài liệu này trả lời hai câu hỏi:

1. Trong toàn bộ việc của một TA, việc nào tự động hoá được, và tới mức nào?
2. Nên làm theo thứ tự nào?

## 2. Bốn mức tự động hoá

| Mức | Tên | Máy làm | Người làm |
|---|---|---|---|
| **M0** | Thủ công | — | Tất cả |
| **M1** | Máy soạn nháp | Soạn nháp, gợi ý | Đọc, sửa, tự gửi hoặc tự quyết |
| **M2** | Máy làm, người duyệt | Chạy hết luồng, dừng ở một cổng duyệt | Bấm duyệt hoặc từ chối ở cổng |
| **M3** | Tự động hoàn toàn | Chạy và gửi ra ngoài | Kiểm tra sau (audit) |

"Tự động hoá hết" trong tài liệu này nghĩa là **mọi việc đều lên được mức cao nhất mà luật và rủi ro cho phép**, không có nghĩa là mọi việc đều lên M3.

## 3. Trần pháp lý: việc nào không được lên M3

| Văn bản | Điểm chính liên quan tới tuyển dụng | Hệ quả |
|---|---|---|
| **Luật Trí tuệ nhân tạo số 134/2025/QH15** (thông qua 10/12/2025, hiệu lực 1/3/2026) | Các phân tích (Luat Vietnam, Conventus) xếp tuyển dụng vào nhóm AI rủi ro cao. Ví dụ được nêu: công cụ tuyển dụng không được tự động loại ứng viên theo tuổi hay dân tộc khi không có căn cứ hợp pháp. Theo Forvis Mazars, danh mục hệ thống rủi ro cao nằm ở Quyết định 33/2026/QĐ-TTg (hiệu lực 15/8/2026); **chưa đối chiếu với văn bản gốc** | AmberX nhiều khả năng thuộc nhóm rủi ro cao. Cần kiểm tra nghĩa vụ đăng ký, đánh giá và giám sát của con người theo văn bản gốc |
| **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** + Nghị định 356/2025 (hiệu lực 1/1/2026) | Theo các bản tóm tắt: lập hồ sơ (profiling) và ra quyết định tự động là hoạt động rủi ro cao, cần consent. Chủ thể dữ liệu có quyền phản đối xử lý. Dữ liệu tuyển dụng phải xoá khi không tuyển, trừ khi có thoả thuận khác (xem [06/60](../06-Database-Reference/vi/60-compliance-and-data-residency.md)) | Cần consent riêng cho việc chấm điểm bằng AI, và phải có cách để ứng viên phản đối |
| **GDPR Điều 22** (khi có ứng viên ở EU) | Người được quyền không chịu quyết định chỉ dựa trên xử lý tự động nếu quyết định đó có tác động đáng kể | Quyết định loại hay mời phỏng vấn phải có người thật quyết |
| **EU AI Act, Phụ lục III** (khi bán cho EU) | Tuyển dụng là hệ thống rủi ro cao. Gói Digital Omnibus dời hạn từ 2/8/2026 sang **2/12/2027**; các nguồn khác nhau về việc gói này đã có hiệu lực chính thức chưa | Chưa phải ưu tiên khi AmberX chỉ dùng ở Việt Nam |
| **Hợp đồng lao động điện tử**: Bộ luật Lao động 2019 Điều 14, Luật Giao dịch điện tử 2023, Nghị định 337 | Hợp đồng điện tử phải qua nhà cung cấp eContract, có chữ ký số được chứng thực, xác thực danh tính, và đưa lên nền tảng quốc gia (theo HSF Kramer, Baker McKenzie) | AmberX chỉ nên soạn thư offer. Ký hợp đồng thì để nhà cung cấp eContract làm |

**Kết luận:** mọi quyết định có tác động tới ứng viên (loại, mời phỏng vấn, offer) dừng ở **M2**. Đây chính là nguyên tắc `PRO-3` đã có trong [spec 07](../02-BA-Specification/07-security-compliance-and-data-governance-spec.md): AmberX hỗ trợ ra quyết định, không tự ra quyết định. Luật mới không làm nguyên tắc này lỗi thời mà còn làm nó chặt hơn.

## 4. Từng việc: tự động được tới đâu

Cột **Giai đoạn** là thứ tự đề xuất ở §6. ❌ là việc không làm.

### 4.1 Trước khi đăng tuyển

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Intake với hiring manager | M1 | Checklist intake, Claude hỏi bù những chỗ còn thiếu rồi sinh `requisition.json` (tiêu chí, trọng số, luật bắt buộc). Người chốt trọng số | 2 |
| Đọc JD ra tiêu chí | M2 | Claude đọc JD, đề xuất tiêu chí, người duyệt trước khi chấm. Đây là chỗ pilot đang nhập tay | **1** |
| Kiểm tra JD (JD Check, spec 14) | M2 | Đã có spec | 2 |
| Mức lương so với thị trường | M1 | Chỉ dùng dữ liệu nội bộ đã tích luỹ, cộng số liệu công khai có nguồn ([03](03-talent-supply-and-jd-market-reference.md)) | 4 |
| Kế hoạch tuyển (vòng, người phỏng vấn) | M1 | Mẫu kế hoạch theo loại vị trí | 2 |

### 4.2 Tìm ứng viên

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Đăng tin lên job board | M2 | TopCV có kết nối bằng access token và webhook, nhưng qua đối tác ATS (ví dụ Base E-Hiring), phụ thuộc gói tài khoản. **Không thấy tài liệu API công khai** | 4 |
| Nhận CV từ job board vào AmberX | M2 | Webhook TopCV. **VietnamWorks ngừng gửi thông tin ứng viên cho đối tác API từ 15/11/2023** vì Nghị định 13, nên vẫn phải tải lên tay (đúng hướng upload-first) | 4 |
| Tìm lại ứng viên cũ trong kho của mình | M2 | Tìm kiếm vector trên dữ liệu của chính mình ([01](01-own-data-asset-and-vector-search.md)), chỉ với người có consent `talent_pool` | 3 |
| Tìm người trên LinkedIn, headhunt, nhắn tiếp cận | ❌ | Vẫn loại, lý do ở [00 §4](00-strategic-direction-decision-log.md): chi phí không có trần, dữ liệu không do mình thu thập, API đóng. Nghiên cứu này không mở lại quyết định đó | — |

### 4.3 Sàng lọc và đánh giá

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Đọc CV PDF/DOCX | M3 | Chuyển file sang text trước khi ẩn danh. Đây là việc nội bộ, không có quyết định nào | **1** |
| Ẩn danh hoá + Privacy Gate | M3 | Đã có. Còn phải che năm tốt nghiệp và thêm NER (phát hiện #9, #10) | **1** (năm TN), 2 (NER) |
| Parser: số năm kinh nghiệm, địa điểm | M2 | Claude rút từ bản đã ẩn danh, `score.py` kiểm tra kiểu dữ liệu | **1** |
| Claude đánh giá theo tiêu chí | M2 | Theo schema spec 04 §4.1. Kiểm tra V2–V4 đã có trong `score.py` | **1** |
| Chấm điểm, xếp hạng, báo cáo | M2 | Đã có. Người duyệt shortlist | **1** |
| Gọi điện sàng lọc | M1 | Máy soạn bộ câu hỏi theo khoảng trống của từng người (động lực, lương mong muốn, thời gian báo nghỉ). Cuộc gọi do người làm. Không làm phỏng vấn bằng giọng AI: đó là quyết định có tác động, và trải nghiệm ứng viên kém | 2 |
| Bộ câu hỏi phỏng vấn | M2 | Sinh từ `missing_requirements` và `why_not_items` đã có | 2 |
| Xếp lịch phỏng vấn | M2 | Google Calendar API hoặc Microsoft Graph tìm giờ trống, gửi lời mời sau khi người duyệt. Theo các khảo sát của nhà cung cấp, xếp lịch chiếm khoảng **35–38% thời gian của recruiter**, là phần tiết kiệm thời gian lớn nhất ngoài bước chấm điểm | 3 |
| Gom feedback phỏng vấn, chuẩn bị debrief | M2 | Mẫu feedback có cấu trúc, Claude tóm tắt và chỉ ra chỗ người phỏng vấn mâu thuẫn nhau. Đây cũng là đầu vào cho spec 15 | 2 |

### 4.4 Offer

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Đề xuất mức offer | M1 | Gợi ý theo dải lương nội bộ, người quyết | 4 |
| Đàm phán, xử lý counter-offer | M0 | Việc dựa trên quan hệ | ❌ |
| Soạn thư offer | M1 | Mẫu + dữ liệu; người gửi | 3 |
| Ký hợp đồng | — | Nhà cung cấp eContract (Nghị định 337), AmberX không làm | ❌ |
| Gọi người tham chiếu | M1 | Máy soạn câu hỏi, người gọi. Cần consent riêng của ứng viên | 4 |

### 4.5 Liên lạc với ứng viên

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Xác nhận đã nhận CV, nhắc lịch | M3 | Mẫu cố định, không chứa đánh giá | 3 |
| Thư từ chối | M2 | Claude soạn theo lý do thật, người duyệt. Không gửi tự động vì đây là kết quả của một quyết định | 3 |
| Giữ chân ứng viên trong thời gian báo nghỉ | M1 | Nhắc việc cho TA | 4 |

### 4.6 Quản trị và báo cáo

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Lưu trạng thái pipeline | M3 | Mỗi lần người bấm duyệt thì ghi vào audit trail (đã có trong spec) | 2 |
| Funnel metrics (time-to-fill, tỉ lệ qua vòng, nguồn) | M3 | Tính từ trạng thái pipeline. Phải có trạng thái thì mới có số | 3 |
| Báo cáo theo kỳ, theo vùng, theo nguồn | M3 | Đã có spec 08, 14 | 3 |
| Consent và xoá dữ liệu đúng hạn | M3 | Job xoá theo sự kiện (kết thúc tuyển), ghi audit. Xem [06/60 §4](../06-Database-Reference/vi/60-compliance-and-data-residency.md) | 2 |
| Cập nhật ATS | M2 | Chỉ khi có ATS thật để kết nối | 4 |

### 4.7 Sau khi tuyển

| Việc | Mức tối đa | Cách làm | Giai đoạn |
|---|---|---|---|
| Ghi kết quả thử việc | M2 | Form ngắn sau 2 tháng. Đây là nhãn "chất lượng tuyển" thật nhất để so ngược với điểm AmberX | 3 |
| So điểm với kết quả thật để chỉnh trọng số | M1 | Báo cáo gợi ý, người chỉnh. Không tự chỉnh trọng số (xem [00 §10](00-strategic-direction-decision-log.md)) | 4 |

## 5. Tổng hợp

| Mức | Số việc | Ví dụ |
|---|---|---|
| M3 | 7 | Đọc file, ẩn danh, nhắc lịch, lưu trạng thái, metrics, xoá dữ liệu |
| M2 | 14 | Đọc JD, đánh giá CV, chấm điểm, xếp lịch, thư từ chối |
| M1 | 9 | Intake, gọi sàng lọc, offer, tham chiếu |
| M0 / không làm | 3 | Sourcing, đàm phán, ký hợp đồng |

21 trên 33 việc có thể để máy chạy (M2, M3), người chỉ còn bấm duyệt ở một số cổng. Phần còn lại cho người là các quyết định và các việc dựa trên quan hệ. Đó cũng là phần giá trị nhất của một TA.

## 6. Thứ tự làm

| Giai đoạn | Nội dung | Hình thức | Điều kiện để bắt đầu |
|---|---|---|---|
| **1 — Tự động hoá luồng chấm điểm** | Đọc PDF/DOCX → ẩn danh → Claude đọc JD và CV → kiểm tra → chấm → báo cáo, chạy bằng một lệnh. **Đã dựng 2026-12-10:** [`amberx-screen`](../.claude/skills/amberx-screen/SKILL.md), kết quả chạy thử ở [phát hiện pilot](../07-Pilot-Test-Run/07-report/REQ-2026-001_phat-hien-sau-chay-thu.md) #11–15 | Claude Code skill trong repo, không cần API key | Không có. Chỉ dùng dữ liệu giả lập |
| 2 — Quanh bước chấm điểm | Intake, bộ câu hỏi phỏng vấn, tóm tắt feedback, trạng thái pipeline, consent. **Phần không cần DB đã dựng 2026-12-11 trong AmberX 2.0:** [06](06-amberx-2.0.md) | Mở rộng skill + spec mới | Quyết định 8 phát hiện về công thức điểm |
| 3 — Liên lạc và lịch | Xếp lịch, thư, nhắc, metrics, kết quả thử việc | Cần kết nối lịch và email | Có DB (Neon) và consent |
| 4 — Tích hợp ngoài | Job board, ATS, offer, dải lương | Backend gọi Anthropic API (spec 04) | Có khách hàng hoặc đối tác thật |

## 7. Điều kiện trước khi dùng dữ liệu thật

1. Quyết định 8 phát hiện về công thức điểm ([pilot](../07-Pilot-Test-Run/07-report/REQ-2026-001_phat-hien-sau-chay-thu.md)). Tự động hoá công thức sai chỉ làm sai nhanh hơn.
2. Che năm tốt nghiệp (phát hiện #9).
3. Luật sư xác nhận: AmberX có thuộc nhóm AI rủi ro cao theo Luật 134/2025 và Quyết định 33/2026 không; consent cho việc chấm bằng AI; hồ sơ chuyển dữ liệu ra nước ngoài khi gửi cho Claude.
4. Không đưa CV của công ty đang làm việc vào khi chưa được phép.

## 8. Nguồn

Pháp lý Việt Nam:
- [Baker McKenzie — Vietnam AI Law: foundation and outlook (2/2026)](https://www.bakermckenzie.com/en/insight/publications/2026/02/vietnam-artificial-intelligence-law-foundation-and-outlook)
- [Rajah & Tann — Luật AI có hiệu lực 1/3/2026](https://www.rajahtannasia.com/viewpoints/new-law-on-artificial-intelligence-takes-effect-on-1-march-2026/)
- [Luat Vietnam — Các điểm mới của Luật AI](https://luatvietnam.vn/legal-updates/novel-provisions-in-the-law-on-artificial-intelligence-and-recommendations-for-further-improvement-892-110200-article.html)
- [Conventus Law — Navigating Vietnam's new AI law](https://conventuslaw.com/report/navigating-vietnams-new-ai-law/)
- [Forvis Mazars — AI adoption in Vietnam (Quyết định 33/2026)](https://www.forvismazars.com/vn/en/insights/vietnam-updates/thought-catalysts/ai-adoption-in-vietnam)
- [Luật BVDLCN 91/2025/QH15 (bản tiếng Anh, LuatVietnam)](https://english.luatvietnam.vn/dan-su/law-on-personal-data-protection-law-no-91-2025-qh15-405135-d1.html)
- [FPF — Making sense of Vietnam's data protection regime (1/2026)](https://fpf.org/wp-content/uploads/2026/01/January-2026-FPF-Issue-Brief-Making-Sense-of-Vietnams-Latest-Data-Protection-and-Governance-Regime-1.pdf)
- [HSF Kramer — Khung hợp đồng lao động điện tử mới](https://www.hsfkramer.com/zh/notes/employment/2026-posts/compliance-check-vietnam-new-electronic-labour-contract-framework)
- [Baker McKenzie — Nghị định mới về hợp đồng lao động điện tử (4/2026)](https://www.bakermckenzie.com/en/insight/publications/2026/04/vietnam-new-decree-on-electronic-labor-contract)

EU:
- [Gibson Dunn — EU AI Act Omnibus agreement](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement)
- [Orrick — Digital Omnibus finalizes 8 changes (7/2026)](https://www.orrick.com/ja-JP/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes)
- [DLA Piper — Proposed deferral of high-risk obligations](https://knowledge.dlapiper.com/dlapiperknowledge/globalemploymentlatestdevelopments/2026/The-Digital-AI-Omnibus-Proposed-deferral-of-high-risk-AI-obligations-under-the-AI-Act)

Tích hợp và thời gian của recruiter:
- [Base — Kết nối Hiring với TopCV](https://help.base.vn/support/solutions/articles/63000285268-base-hiring-guide-to-integrating-hiring-and-topcv)
- [Base — Kết nối với VietnamWorks](https://help.base.vn/support/solutions/articles/63000285269-base-e-hiring-how-to-integrate-hiring-with-vietnamwork)
- [UC Today — Hiring AI stops at the apply button](https://www.uctoday.com/talent-hcm-platforms/hiring-ai-stops-at-the-apply-button-benchmark-study-finds/) (số liệu của nhà cung cấp)
- [GoodTime — Hiring statistics](https://goodtime.io/blog/talent-operations/hiring-statistics/) (số liệu của nhà cung cấp)
