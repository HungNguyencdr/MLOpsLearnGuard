"use client";

import { useEffect, useState } from "react";
import { CohortSelector } from "@/components/CohortSelector";
import { PredictionTable } from "@/components/common/PredictionTable";
import { useCohort } from "@/context/CohortContext";
import { errorMessage, requestJson } from "@/lib/client";
import type { CohortSummaryResponse } from "@/lib/types";

export function StudentDirectory() {
  const { selectedCohortId, loading: cohortsLoading } = useCohort();
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [riskOnly, setRiskOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<CohortSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => { setPage(1); }, [selectedCohortId, search, status, riskOnly]);
  useEffect(() => {
    if (!selectedCohortId || cohortsLoading) return;
    let cancelled = false;
    setLoading(true);
    const params = new URLSearchParams({ page: String(page), page_size: "20", risk_only: String(riskOnly) });
    if (search) params.set("search", search);
    if (status) params.set("status", status);
    requestJson<CohortSummaryResponse>(`/api/cohorts/${encodeURIComponent(selectedCohortId)}/predictions?${params}`)
      .then((result) => { if (!cancelled) { setData(result); setError(""); } })
      .catch((cause) => { if (!cancelled) setError(errorMessage(cause)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [selectedCohortId, cohortsLoading, page, search, status, riskOnly]);

  return <main>
    <header className="page-head"><div><div className="eyebrow">QUẢN LÝ HỒ SƠ</div><h1>Sinh viên</h1><p>Xem dự báo, bằng chứng và tiến trình hỗ trợ theo từng hồ sơ.</p></div><CohortSelector /></header>
    <form className="filter-bar" onSubmit={(event) => { event.preventDefault(); setPage(1); setSearch(query.trim()); }}>
      <div className="search"><input aria-label="Tìm mã sinh viên" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm mã sinh viên…" /></div>
      <button className="secondary" type="submit">Tìm</button>
      <select aria-label="Lọc trạng thái dự báo" value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">Tất cả trạng thái</option><option value="READY">Sẵn sàng</option><option value="INSUFFICIENT_DATA">Thiếu dữ liệu</option><option value="PREDICTION_FAILED">Dự báo lỗi</option>
      </select>
      <label><input type="checkbox" checked={riskOnly} onChange={(event) => setRiskOnly(event.target.checked)} /> Chỉ vượt ngưỡng</label>
    </form>
    {error && <div className="fallback-note" role="alert">{error}</div>}
    {!cohortsLoading && !selectedCohortId && <div className="fallback-note" role="status">Chưa có cohort để hiển thị. Kiểm tra kết nối backend hoặc nhập dữ liệu.</div>}
    <section className="panel table-panel">{loading && selectedCohortId ? <div className="empty-state">Đang tải danh sách…</div> : <PredictionTable items={data?.items || []} />}
      {data && data.total_pages > 1 && <div className="pagination"><span>Trang {data.page}/{data.total_pages} · {data.total} hồ sơ</span><div><button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Trước</button><button type="button" disabled={page >= data.total_pages} onClick={() => setPage((value) => value + 1)}>Sau</button></div></div>}
    </section>
  </main>;
}
