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

  useEffect(() => {
    if (!selectedCohortId || cohortsLoading) return;
    let cancelled = false;
    setLoading(true);
    setData(null);
    requestJson<CohortSummaryResponse>(`/api/cohorts/${encodeURIComponent(selectedCohortId)}/predictions?page=1&page_size=5&risk_only=true`)
      .then((result) => { if (!cancelled) { setData(result); setError(""); } })
      .catch((cause) => { if (!cancelled) setError(errorMessage(cause)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [selectedCohortId, cohortsLoading]);

  const stats = data?.stats;
  const isLoading = loading && Boolean(selectedCohortId);
  return <main>
    <header className="page-head"><div><div className="eyebrow">CỐ VẤN HỌC TẬP</div><h1>Tổng quan học tập</h1><p>Ưu tiên hồ sơ cần xem xét theo dữ liệu đến hết ngày 27.</p></div><CohortSelector /></header>
    <div className="notice"><strong>Dữ liệu chốt tại cuối ngày 27.</strong><span>Dự báo là tín hiệu hỗ trợ, không phải kết luận về sinh viên.</span>{currentCohort?.is_demo && <span className="demo-label">SYNTHETIC DEMO</span>}</div>
    {cohortError && (
      <div className="fallback-note" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><b>Lỗi kết nối máy chủ:</b> {cohortError}</span>
        <button type="button" className="secondary" onClick={() => void refreshCohorts()}>Thử lại</button>
      </div>
    )}
    {error && <div className="fallback-note" role="alert">{error}</div>}
    {!cohortsLoading && !cohortError && !selectedCohortId && <div className="fallback-note" role="status">Chưa có cohort để hiển thị. Vui lòng nạp dữ liệu hoặc kiểm tra trạng thái hệ thống.</div>}
    <section className="metrics" aria-label="Số liệu cohort">
      <MetricCard label="Hồ sơ trong cohort" value={isLoading ? "…" : stats?.total ?? 0} note="Theo học phần và kỳ học đã chọn" tone="blue" icon="users" />
      <MetricCard label="Vượt ngưỡng rủi ro" value={isLoading ? "…" : stats?.high_risk_count ?? 0} note="Cần cố vấn xem xét bằng chứng" tone="amber" icon="alert" />
      <MetricCard label="Dự báo sẵn sàng" value={isLoading ? "…" : stats?.ready_count ?? 0} note="Có điểm và ngưỡng hợp lệ" tone="green" icon="check" />
    </section>
    <section className="panel"><div className="panel-head"><div><h2>Hồ sơ cần xem trước</h2><p>Sắp theo điểm rủi ro; chỉ gồm bản ghi vượt ngưỡng.</p></div><Link className="secondary" href="/students">Xem tất cả</Link></div>
      {isLoading ? <div className="empty-state">Đang tải hồ sơ…</div> : <PredictionTable items={data?.items || []} compact />}
    </section>
    <section className="workflow-summary" aria-label="Quy trình cố vấn"><div><span className="step current">1</span><p><b>Xem bằng chứng</b><small>Đối chiếu dữ liệu</small></p></div><i/><div><span className="step">2</span><p><b>Duyệt brief</b><small>Cố vấn kiểm tra</small></p></div><i/><div><span className="step">3</span><p><b>Quyết định</b><small>Do cố vấn xác nhận</small></p></div><i/><div><span className="step">4</span><p><b>Theo dõi</b><small>Can thiệp và follow-up</small></p></div></section>
  </main>;
}
