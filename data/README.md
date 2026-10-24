# OULAD

Đặt bản OULAD CSV được phép sử dụng trong `data/raw/`. Pipeline yêu cầu `studentInfo.csv`, `studentRegistration.csv`, `studentVle.csv`, `studentAssessment.csv`, `assessments.csv`, `courses.csv`. Raw data không được commit.

Có thể tải bản UCI bằng `python scripts/download_oulad.py`. Nguồn: [UCI OULAD](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset), Kuzilek, Hlosta & Zdrahal (2015), DOI 10.24432/C5KK69, giấy phép CC BY 4.0. Script ghi SHA-256 archive và từng CSV vào `source_manifest.json` (không commit).

Ghi lại nguồn, phiên bản và checksum SHA-256 của từng CSV trong manifest tạo bởi `prepare`. Lần chạy ngày 2026-10-23 dùng archive SHA-256 `f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4`; manifest CSV chi tiết nằm trong `data/raw/source_manifest.json` tại máy chạy và không được commit.

Feature hiện dùng **chỉ LMS click** có `date` trong `[0,27]`. `studentAssessment` được nạp và kiểm tra schema nhưng không dùng score: OULAD không cung cấp ngày công bố điểm để chứng minh score đã khả dụng tại cutoff. `final_result` chỉ tạo target; `date_unregistration` chỉ xác định cohort và tính hợp lệ của nhãn.
