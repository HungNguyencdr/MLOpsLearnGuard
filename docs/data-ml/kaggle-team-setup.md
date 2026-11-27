# Làm việc nhóm với OULAD Data Miner trên Kaggle

Notebook `scripts/ouladdataminer.ipynb` chạy được cả ở local và trên Kaggle với cùng code. Tài liệu này là quy trình để cả nhóm dùng chung một dataset, một notebook và lấy đúng output về repo.

## 1. Chuẩn bị dữ liệu (một người làm, cả nhóm dùng lại)

```bash
python scripts/download_oulad.py
```

Script tải archive UCI (DOI `10.24432/C5KK69`, CC BY 4.0) và giải nén 6 CSV cần thiết vào `data/raw/`:

`studentInfo.csv`, `studentRegistration.csv`, `studentVle.csv`, `vle.csv`, `studentAssessment.csv`, `assessments.csv`

`data/raw/source_manifest.json` ghi SHA-256 của archive và từng CSV. `data/raw/` nằm trong `.gitignore`, không commit dữ liệu.

## 2. Tạo Kaggle Dataset cho nhóm

1. Kaggle → **Datasets** → **New Dataset**.
2. Upload 6 CSV ở trên (không cần nén, không upload `oulad-uci-349.zip` 467 MB).
3. Đặt title dạng `oulad-uci-349`, license **CC BY 4.0**, description ghi citation: Kuzilek, Hlosta & Zdrahal (2015), DOI `10.24432/C5KK69`.
4. Sau khi tạo, slug có dạng `kaggle.com/datasets/<owner>/oulad-uci-349`. Ghi slug này vào README nhóm.
5. **Sharing**: `Private` + mời collaborator nếu dữ liệu chỉ dùng nội bộ; `Public` nếu muốn chia sẻ công khai. Dataset private vẫn Add Data được cho người được mời.

Mỗi lần upload lại, Kaggle tạo **version mới**. Notebook đang attach version cũ sẽ không tự cập nhật — xem mục 4.

## 3. Tạo Notebook và gắn dataset

1. Kaggle → **Code** → **New Notebook**.
2. Notebook Settings (bên phải):
   * **Accelerator**: None (CPU là đủ, train vài phút).
   * **Internet**: Off (không cần mạng; notebook không cài package).
   * **Persistence**: Files only.
3. **Add Input** → **Your Datasets** → chọn dataset ở mục 2. Chỉ attach **một** dataset OULAD để `find_data_dir()` không chọn nhầm thư mục khi có nhiều bản CSV.
4. Đưa notebook vào Kaggle bằng một trong hai cách:
   * **File → Import Notebook** rồi upload `scripts/ouladdataminer.ipynb`, hoặc
   * CLI: xem mục 6.
5. **Run All**. Cell đầu tự dò `/kaggle/input` (hàm `find_data_dir()`), không cần sửa đường dẫn như bản cũ hardcode slug `anlgrbz/...`.

Kết quả đúng cần thấy:

* `Thư mục dữ liệu OULAD: /kaggle/input/<slug>` (hoặc thư mục con chứa CSV)
* `Tổng số bản thể ...: 27553`, tỷ lệ `target = 1` khoảng `0.4416`
* `df_final` có 27.553 dòng, 33 feature + 3 cột định danh + `target`

## 4. Version pin để cả nhóm ra cùng kết quả

* Ghi rõ trong README nhóm: **dataset slug + version** và **notebook version** đang dùng.
* Khi cần đổi dataset: **Add Input → Datasets → chọn đúng version** (Kaggle cho chọn version thay vì "latest"), rồi Run All và so lại 27.553 dòng.
* Không đổi `CUTOFF_DAY`, danh sách feature và thứ tự feature nếu chưa cập nhật `src/learnguard/contracts.py` + `artifacts/models/legacy/pretrained_models.json`. Manifest `pretrained_models.json` ghi danh sách 33 feature theo đúng thứ tự; loader `pretrained.py` đã được gỡ nên phải tự kiểm tra thứ tự khi so `.pkl` với notebook.
* Giữ `random_state=42` và split 70/15/15 như hiện tại để số liệu so sánh được giữa các thành viên.

## 5. Chia sẻ và cộng tác

* **Notebook dùng chung**: để `Public` (ai có link cũng xem) hoặc `Private` + **Settings → Sharing → Add collaborator** (cần username Kaggle của từng thành viên).
* **Quy ước làm việc**: mỗi người bấm **Copy & Edit** (hoặc **Fork**) để tạo bản riêng, đặt tên `oulad-<mục tiêu>-<tên>`; chỉ bản chính được cập nhật từ kết quả đã thống nhất. Không sửa trực tiếp bản chính khi người khác đang chạy.
* Dùng **comment** trên cell và **Versions** của notebook để review thay đổi thay vì copy file qua chat.
* Chỉ một người giữ quyền cập nhật Kaggle Dataset; dataset là nguồn dữ liệu duy nhất của nhóm, tránh mỗi người upload một bản CSV khác nhau.

## 6. Lấy output về repo

1. **Save Version** → **Save & Run All (Commit)**. Notebook chạy từ đầu đến cuối.
2. Tab **Output** của version vừa lưu có `lr_model.pkl` và `lgb_model.pkl` (ghi vào `/kaggle/working`), tải về.
3. Các `.pkl` này là artifact nghiên cứu. Nếu cập nhật bộ đối chiếu, đặt file vào `artifacts/models/legacy/`, cập nhật checksum/threshold/runtime trong `pretrained_models.json` cùng thư mục. `pretrained.py` và `tests/test_pretrained.py` đã được gỡ, nên manifest chỉ còn là hồ sơ tham chiếu và không có test nào kiểm tra `.pkl`. `batch-predict` không nạp `.pkl`. Muốn thay model đang phục vụ, cần xuất pipeline tương thích thành `model_pipeline.joblib`, kiểm tra 33 feature/thứ tự, runtime, threshold và chất lượng, rồi cập nhật artifact được đóng gói. Repo chưa tự động tải hoặc promote artifact từ Kaggle.

**Pin phiên bản package trước khi lưu `.pkl`.** Loader yêu cầu đúng `scikit-learn==1.6.1`:

```python
!pip install -q scikit-learn==1.6.1 lightgbm==4.7.0
```

Kaggle image mới có thể có scikit-learn khác 1.6.1; manifest đã ghi phiên bản runtime nhưng không còn loader nào từ chối `.pkl` sai phiên bản, nên phải tự đối chiếu trước khi dùng kết quả.

## 7. Kaggle CLI (tuỳ chọn)

Cần token cá nhân: Kaggle → **Account → Create New API Token** → lưu `~/.kaggle/kaggle.json`, `chmod 600`. Không commit file này.

```bash
pip install kaggle

# Tải dataset của nhóm về đúng thư mục ETL
kaggle datasets download -d <owner>/oulad-uci-349 -p data/raw --unzip

# Đẩy notebook lên (metadata đặt cạnh notebook trong scripts/)
kaggle kernels push -p scripts

# Lấy output của version mới nhất
kaggle kernels output <owner>/<kernel-slug> -p artifacts/models
```

Mẫu có sẵn ở `scripts/kernel-metadata.json`; đổi `id`, `dataset_sources` theo username nhóm:

```json
{
  "id": "your-username/oulad-learnguard",
  "title": "OULAD LearnGuard",
  "code_file": "ouladdataminer.ipynb",
  "language": "python",
  "kernel_type": "notebook",
  "is_private": true,
  "enable_gpu": false,
  "enable_internet": false,
  "dataset_sources": ["your-username/oulad-uci-349"],
  "competition_sources": [],
  "kernel_sources": [],
  "model_sources": []
}
```

## 8. Lưu ý môi trường

* **Local**: cần ≥ 4 GB RAM trống (`studentVle.csv` ~450 MB) và Python 3.10–3.13. `pandas==2.3.3` chạy trên Python 3.14 hiện lỗi `pivot_table` MultiIndex (index bị gộp sai, `df_final` phình lên 53.225 dòng) — dùng Python 3.12/3.13 hoặc container của repo.
* **Kaggle**: RAM 16 GB+ nên không gặp giới hạn này; vẫn nên pin scikit-learn như mục 6 nếu lấy `.pkl`.
* Notebook có nguy cơ leakage `assess_cma_avg_score` (OULAD không có ngày công bố điểm), xem `docs/data-ml/pretrained-models.md` trước khi dùng kết quả cho quyết định thật.
