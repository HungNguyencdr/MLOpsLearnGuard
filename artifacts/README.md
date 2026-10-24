# Model artifacts

`artifacts/models` chứa `.joblib` và manifest JSON do `train` sinh ra. File model không commit; lưu kèm checksum, dataset checksum, seed, split, threshold và metrics. Chỉ nạp artifact tin cậy do chính pipeline tạo vì `joblib` là định dạng thực thi khi deserialize.
