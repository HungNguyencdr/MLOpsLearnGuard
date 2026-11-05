"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CohortSelector } from "@/components/CohortSelector";
import { MetricCard } from "@/components/common/MetricCard";
import { PredictionTable } from "@/components/common/PredictionTable";
import { useCohort } from "@/context/CohortContext";
import { errorMessage, requestJson } from "@/lib/client";
import type { CohortSummaryResponse } from "@/lib/types";

export function OverviewDashboard() {
  const { selectedCohortId, currentCohort, loading: cohortsLoading, error: cohortError, refreshCohorts } = useCohort();
  const [data, setData] = useState<CohortSummaryResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [fetchKey, setFetchKey] = useState(0);

  useEffect(() => {
    if (!selectedCohortId || cohortsLoading) return;
    let cancelled = false;
    setLoading(true);
    setData(null);
    setError("");
    requestJson<CohortSummaryResponse>(`/api/cohorts/${encodeURIComponent(selectedCohortId)}/predictions?page=1&page_size=5&risk_only=true`)
      .then((result) => { if (!cancelled) { setData(result); setError(""); } })
      .catch((cause) => { if (!cancelled) setError(errorMessage(cause)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [selectedCohortId, cohortsLoading, fetchKey]);

  const stats = data?.stats;
  const isLoading = loading && Boolean(selectedCohortId);
  return <main>
    <header className="page-head"><div><h1>Tổng quan học tập</h1></div><CohortSelector /></header>
    {currentCohort?.is_demo && <div className="notice"><span className="demo-label">SYNTHETIC DEMO</span></div>}
    {cohortError && (
      <div className="fallback-note" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><b>Lỗi kết nối máy chủ:</b> {cohortError}</span>
        <button type="button" className="secondary" onClick={() => void refreshCohorts()}>Thử lại</button>
      </div>
    )}
    {error && <div className="fallback-note" role="alert">{error} <button type="button" className="secondary" onClick={() => setFetchKey((value) => value + 1)}>Thử lại dữ liệu</button></div>}
    {!cohortsLoading && !cohortError && !selectedCohortId && <div className="fallback-note" role="status">Chưa có cohort để hiển thị. Vui lòng nạp dữ liệu hoặc kiểm tra trạng thái hệ thống.</div>}
    <section className="metrics" aria-label="Số liệu cohort">
      <MetricCard label="Hồ sơ trong cohort" value={isLoading ? "…" : stats?.total ?? "—"} note="Theo học phần và kỳ học đã chọn" tone="blue" icon="users" />
      <MetricCard label="Vượt ngưỡng rủi ro" value={isLoading ? "…" : stats?.high_risk_count ?? "—"} note="Cần cố vấn xem xét bằng chứng" tone="amber" icon="alert" />
      <MetricCard label="Dự báo sẵn sàng" value={isLoading ? "…" : stats?.ready_count ?? "—"} note="Có điểm và ngưỡng hợp lệ" tone="green" icon="check" />
    </section>
    <section className="panel"><div className="panel-head"><div><h2>Hồ sơ cần xem trước</h2></div><Link className="secondary" href="/students">Xem tất cả</Link></div>
      {isLoading ? <div className="empty-state">Đang tải hồ sơ…</div> : <PredictionTable items={data?.items || []} compact />}
    </section>
  </main>;
}
