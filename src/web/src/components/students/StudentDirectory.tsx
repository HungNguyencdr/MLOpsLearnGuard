"use client";

import { useEffect, useState } from "react";
import { CohortSelector } from "@/components/CohortSelector";
import { PredictionTable } from "@/components/common/PredictionTable";
import { useCohort } from "@/context/CohortContext";
import { errorMessage, requestJson } from "@/lib/client";
import type { CohortSummaryResponse } from "@/lib/types";

export function StudentDirectory() {
  const { selectedCohortId, loading: cohortsLoading, error: cohortError, refreshCohorts } = useCohort();
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [riskOnly, setRiskOnly] = useState(false);
  const [sortBy, setSortBy] = useState<"risk_score" | "id_student">("risk_score");
  const [sortDir, setSortDir] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<CohortSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [fetchKey, setFetchKey] = useState(0);

  useEffect(() => {
    setPage(1);
  }, [selectedCohortId, search, status, riskOnly, sortBy, sortDir]);

  useEffect(() => {
    if (!selectedCohortId || cohortsLoading) return;
    let cancelled = false;
    setLoading(true);
    const params = new URLSearchParams({
      page: String(page),
      page_size: "20",
      risk_only: String(riskOnly),
      sort_by: sortBy,
      sort_dir: sortDir,
    });
    if (search) params.set("search", search);
    if (status) params.set("status", status);

    requestJson<CohortSummaryResponse>(
      `/api/cohorts/${encodeURIComponent(selectedCohortId)}/predictions?${params}`
    )
      .then((result) => {
        if (!cancelled) {
          setData(result);
          setError("");
        }
      })
      .catch((cause) => {
        if (!cancelled) {
          setData(null);
          setError(errorMessage(cause));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCohortId, cohortsLoading, page, search, status, riskOnly, sortBy, sortDir, fetchKey]);

  const handleSortChange = (combinedValue: string) => {
    const separator = combinedValue.lastIndexOf("_");
    const field = combinedValue.slice(0, separator) as "risk_score" | "id_student";
    const dir = combinedValue.slice(separator + 1) as "asc" | "desc";
    setSortBy(field);
    setSortDir(dir);
  };

  return (
    <main>
      <header className="page-head">
        <div>
          <div className="eyebrow">QUẢN LÝ HỒ SƠ</div>
          <h1>Sinh viên</h1>
          <p>Xem dự báo, bằng chứng và tiến trình hỗ trợ theo từng hồ sơ.</p>
        </div>
        <CohortSelector />
      </header>

      <form
        className="filter-bar"
        onSubmit={(event) => {
          event.preventDefault();
          setPage(1);
          setSearch(query.trim());
        }}
      >
        <div className="search">
          <input
            aria-label="Tìm mã sinh viên"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Tìm mã sinh viên…"
          />
        </div>
        <button className="secondary" type="submit">
          Tìm
        </button>

        <select
          aria-label="Lọc trạng thái dự báo"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          <option value="">Tất cả trạng thái</option>
          <option value="READY">Sẵn sàng</option>
          <option value="INSUFFICIENT_DATA">Thiếu dữ liệu</option>
          <option value="PREDICTION_FAILED">Dự báo lỗi</option>
        </select>

        <select
          aria-label="Sắp xếp danh sách"
          value={`${sortBy}_${sortDir}`}
          onChange={(event) => handleSortChange(event.target.value)}
        >
          <option value="risk_score_desc">Điểm rủi ro (Cao → Thấp)</option>
          <option value="risk_score_asc">Điểm rủi ro (Thấp → Cao)</option>
          <option value="id_student_asc">Mã sinh viên (A → Z)</option>
          <option value="id_student_desc">Mã sinh viên (Z → A)</option>
        </select>

        <label>
          <input
            type="checkbox"
            checked={riskOnly}
            onChange={(event) => setRiskOnly(event.target.checked)}
          />{" "}
          Chỉ vượt ngưỡng
        </label>
      </form>

      {cohortError && (
        <div className="fallback-note" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span><b>Lỗi kết nối máy chủ:</b> {cohortError}</span>
          <button type="button" className="secondary" onClick={() => void refreshCohorts()}>Thử lại</button>
        </div>
      )}

      {error && (
        <div className="fallback-note" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span><b>Lỗi tải dữ liệu:</b> {error}</span>
          <button type="button" className="secondary" onClick={() => setFetchKey((k) => k + 1)}>Thử lại</button>
        </div>
      )}

      {!cohortsLoading && !cohortError && !selectedCohortId && (
        <div className="fallback-note" role="status">
          Chưa có cohort để hiển thị. Vui lòng nạp dữ liệu hoặc kiểm tra trạng thái hệ thống.
        </div>
      )}

      <section className="panel table-panel">
        {loading && selectedCohortId ? (
          <div className="empty-state">Đang tải danh sách…</div>
        ) : (
          <PredictionTable items={data?.items || []} />
        )}
        {data && data.total_pages > 1 && (
          <div className="pagination">
            <span>
              Trang {data.page}/{data.total_pages} · {data.total} hồ sơ
            </span>
            <div>
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((value) => value - 1)}
              >
                Trước
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((value) => value + 1)}
              >
                Sau
              </button>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
