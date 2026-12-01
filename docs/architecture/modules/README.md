# Các module LearnGuard

Các trang này ánh xạ bốn lớp của [thiết kế hệ thống](../system-design.md) vào mã nguồn. Bản ánh xạ gốc lập tại commit `8d5d0fd`; [trạng thái hiện tại](../../operations/progress.md) ghi các thay đổi đã đối chiếu tới merge commit `55a322b`. Mỗi trang nêu trách nhiệm, dữ liệu vào/ra, đường dẫn và giới hạn triển khai.

| Module | Tài liệu | Vị trí chính |
|---|---|---|
| Web và BFF | [web-bff.md](web-bff.md) | `src/web/src/` |
| Core API và workflow | [core-api.md](core-api.md) | `src/learnguard/api.py`, `contracts.py` |
| Dữ liệu OULAD và snapshot | [data-pipeline.md](data-pipeline.md) | `data.py`, `postgres_data.py`, `cli.py` |
| ML batch serving | [ml-serving.md](ml-serving.md) | `ml_service.py`, `model_pipeline.joblib` |
| Brief và assistant LLM | [advisor-llm.md](advisor-llm.md) | `advisor.py`, `assistant_context.py` |
| Persistence và audit | [persistence-audit.md](persistence-audit.md) | `db.py`, `migrations/` |
| Danh tính và phân quyền | [identity-security.md](identity-security.md) | `oidc.py`, `api.py`, `src/web/src/auth.ts` |

Các module là ranh giới logic trong một repository; bảng này không ngụ ý mỗi module là một service mạng. Đường chạy container được mô tả trong `compose.yaml` và [system-design.md](../system-design.md#2-các-container-và-quan-hệ-chạy).
