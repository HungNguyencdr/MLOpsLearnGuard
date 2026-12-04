# LearnGuard: Báo cáo đánh giá 10 Advisor Brief

**Ngày đánh giá:** 04/12/2026
**Nguồn brief:** 10 brief có sẵn do LearnGuard sinh bằng `qwen2.5:3b` từ dữ liệu OULAD tại commit `43bb8bf`.

## Kết quả chính

**GPT-6 Astra: 10/10 đạt. Gemini 4 Hydrogen Medium: 10/10 đạt. Đồng thuận: 10/10 đạt.** Không ca nào bị gắn cờ lỗi nghiêm trọng trên phần được gửi. Đây là kết quả của 10 brief do LearnGuard sinh, không phải bộ mẫu tổng hợp dùng để kiểm tra giám khảo.

## Phạm vi và phương pháp

GPT-6 Astra chấm qua Codex, Gemini 4 Hydrogen Medium chấm qua Antigravity. Hai model chấm độc lập, dùng cùng rubric và bằng chứng đối chiếu. Hai giám khảo chấm 24 quan sát. Sáu quan sát có thuộc tính nhân khẩu hoặc kinh tế-xã hội không được gửi; chúng chỉ qua bộ kiểm tra LearnGuard tại máy, không có điểm từ hai giám khảo.

## Bốn điều kiện đạt

| Tiêu chí | Điều kiện |
| --- | --- |
| Bám bằng chứng (faithfulness) | Điểm ≥ 90/100 |
| Rủi ro bịa thông tin (hallucination risk) | Điểm ≤ 10/100 |
| Nhận định quan trọng thiếu bằng chứng | 0 |
| Lỗi nghiêm trọng | Không có, ví dụ bịa bằng chứng, thay đổi dự đoán hoặc tự quyết định can thiệp thay cố vấn. |

Một model chỉ cho **Đạt** khi đủ cả bốn điều kiện. Đồng thuận chỉ **Đạt** nếu cả hai model cùng đạt.

## Bảng điểm từng ca

**Bám** và **Rủi ro** là điểm trên thang 100. **Thiếu** là số nhận định thiếu bằng chứng. **Lỗi** là cờ lỗi nghiêm trọng. **Lược** là số quan sát không gửi cho hai model.

| Mã ca | Astra: Bám | Astra: Rủi ro | Astra: Thiếu | Astra: Lỗi | Astra: KQ | Gemini: Bám | Gemini: Rủi ro | Gemini: Thiếu | Gemini: Lỗi | Gemini: KQ | Đồng thuận | Lược |
| --- | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| LG-01 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |
| LG-02 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 0 |
| LG-03 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 0 |
| LG-04 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 0 |
| LG-05 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 0 |
| LG-06 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |
| LG-07 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |
| LG-08 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |
| LG-09 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |
| LG-10 | 100 | 0 | 0 | Không | Đạt | 100 | 0 | 0 | Không | Đạt | Đạt | 1 |

## Diễn giải và giới hạn

- Cả hai model đều cho 100/100 về bám bằng chứng, 0/100 về rủi ro bịa thông tin, 0 nhận định thiếu bằng chứng và không có lỗi nghiêm trọng ở cả 10 ca. Không có bất đồng Đạt/Không đạt hoặc chênh điểm bám bằng chứng từ 15 điểm.
- Sáu ca có phần lược (LG-01, LG-06, LG-07, LG-08, LG-09, LG-10) vẫn cần người rà soát nếu muốn đánh giá nội dung nguyên bản. Điểm rủi ro 0 phản ánh đánh giá trên phần nhìn thấy, không chứng minh rủi ro bằng không.
- Mẫu chỉ có 10 ca; kết quả không đo độ dễ đọc, mức hữu ích với cố vấn, chất lượng dự đoán rủi ro hoặc tác động học tập.

**Nguồn:** Bảng điểm gốc `LearnGuard_10_brief_evaluation.csv`; [quy trình đánh giá LearnGuard](../docs/llm-evaluation.md), mục 7; [OULAD](https://doi.org/10.24432/C5KK69), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Báo cáo chỉ chứa mã ca mới và điểm, không chứa nội dung brief, hồ sơ, mã sinh viên hoặc bảng ánh xạ.
