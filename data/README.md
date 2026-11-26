# OULAD

Đặt bản OULAD CSV được phép sử dụng trong `data/raw/`. Pipeline yêu cầu `studentInfo.csv`, `studentRegistration.csv`, `studentVle.csv`, `vle.csv`, `studentAssessment.csv`, `assessments.csv`. Raw data không được commit.

Có thể tải bản UCI bằng `python scripts/download_oulad.py` (script cũng giải nén `vle.csv` cho notebook). Chạy notebook và cộng tác nhóm trên Kaggle: xem [Kaggle cho nhóm](../docs/data-ml/kaggle-team-setup.md). Nguồn: [UCI OULAD](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset), Kuzilek, Hlosta & Zdrahal (2015), DOI 10.24432/C5KK69, giấy phép CC BY 4.0. Script ghi SHA-256 archive và từng CSV vào `source_manifest.json` (không commit).

`import-oulad` băm sáu CSV thành một dataset fingerprint SHA-256, suy ra `dataset_version` dạng `oulad-<16 hex>` và ghi fingerprint/version/số hàng/content checksum vào PostgreSQL. Nhập lặp cùng bộ file không tạo bản ghi trùng; `prepare` kiểm tra lại checksum trước khi dùng và có thể pin đúng bản bằng `--dataset-version`/`--dataset-sha256`. Chi tiết định danh và truy vết trong [data dictionary](../docs/data-ml/data-dictionary.md) và [rà soát nhập liệu](../docs/data-ml/data-ingestion-review.md).

Feature hiện tại là 33 cột của `scripts/ouladdataminer.ipynb`: profile/đăng ký, tổng hợp VLE click trong ngày 0–27 và tổng hợp bài nộp (`assess_submitted_count`, `assess_cma_avg_score`, `assess_avg_days_late`) theo `date_submitted` 0–27. `final_result` chỉ tạo target; `date_unregistration` chỉ xác định cohort và tính hợp lệ của nhãn. OULAD không có ngày công bố điểm, nên **`assess_cma_avg_score` có nguy cơ temporal leakage và chưa được chứng minh khả dụng tại cutoff**; xem Q-01 trong [rà soát nhập liệu](../docs/data-ml/data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm).
