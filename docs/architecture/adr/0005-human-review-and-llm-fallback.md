# ADR 0005 Tách brief review khỏi case decision và giữ fallback

- **Trạng thái:** Đang áp dụng trên `main`.
- **Nguồn thiết kế:** draw.io có Human-in-the-Loop Review, API Status và Rule-based Template; Technical Design Revised mục 6–8.

## Bối cảnh

LLM có thể timeout, trả nội dung sai hoặc thiếu bằng chứng; dự báo ML vẫn phải xem được. Duyệt văn bản do AI tạo và quyết định hỗ trợ sinh viên là hai hành động khác nhau. Việc gộp chúng khiến một brief được duyệt có thể bị hiểu là lệnh can thiệp tự động.

## Quyết định hiện tại

Backend lưu prediction độc lập với `advisor_briefs`. Brief được sinh theo yêu cầu, gắn status/method, có rule template fallback khi provider không dùng được. Review brief dùng `approve`, `edit`, `reject` cùng `base_version`; `case_decisions` lưu `intervene`, `monitor`, `dismiss`. Intervention/follow-up là bản ghi thủ công sau decision phù hợp. Audit ghi actor, request và chuyển trạng thái.

## Hệ quả và giới hạn

Frontend phải hiển thị nhãn fallback và không trình bày nội dung LLM như bằng chứng mới. Score cao hay brief được approve không tự tạo intervention. Validator kiểm tra một phần schema/evidence/unsafe terms; đánh giá factual grounding và guideline cần rubric có người kiểm tra như Technical Design yêu cầu. Xem [module Advisor LLM](../modules/advisor-llm.md) và [Core API](../modules/core-api.md).
