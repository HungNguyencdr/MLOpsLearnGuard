"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { RiskPrediction } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";
import { StatusBadge } from "@/components/StatusBadge";
import { PredictionSummary } from "./PredictionSummary";
import { EvidencePanel } from "./EvidencePanel";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { BriefCard } from "@/components/brief/BriefCard";
import { CaseWorkflow } from "@/components/cases/CaseWorkflow";

export function PredictionDetail({ predictionId }: { predictionId: string }) {
  const [prediction, setPrediction] = useState<RiskPrediction | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | undefined>(undefined);

  useEffect(() => {
    let cancelled = false;
    requestJson<RiskPrediction>(`/api/predictions/${encodeURIComponent(predictionId)}`)
      .then((result) => {
        if (!cancelled) setPrediction(result);
      })
      .catch((cause) => {
        if (!cancelled) setError(errorMessage(cause));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [predictionId]);

  const handleOpenEvidence = (evidenceId?: string) => {
    setSelectedEvidenceId(evidenceId);
    setDrawerOpen(true);
  };

  if (loading) return <div className="detail-page">Đang tải hồ sơ…</div>;
  if (error || !prediction)
    return (
      <div className="detail-page">
        <Link className="back" href="/students">
          ‹ Quay lại Sinh viên
        </Link>
        <div className="empty-state" role="alert">
          {error || "Không tìm thấy hồ sơ"}
        </div>
      </div>
    );

  return (
    <div className="detail-page">
      <div className="detail-top">
        <Link className="back" href="/students">
          ‹ Quay lại Sinh viên
        </Link>
        {prediction.is_demo && <span className="demo-label">SYNTHETIC DEMO</span>}
      </div>

      {prediction.status !== "READY" ? (
        <div className="state-modal" role="status">
          <StatusBadge tone={prediction.status === "PREDICTION_FAILED" ? "danger" : "neutral"}>
            {prediction.status}
          </StatusBadge>
          <h2>
            {prediction.status === "INSUFFICIENT_DATA"
              ? "Chưa đủ dữ liệu để dự báo"
              : "Không thể tạo dự báo"}
          </h2>
          <p>
            Hồ sơ này không có điểm rủi ro hoặc ngưỡng hợp lệ. Cố vấn có thể xem lại khi dữ liệu được cập nhật.
          </p>
        </div>
      ) : (
        <div className="detail-grid">
          <div>
            <PredictionSummary prediction={prediction} />
            <EvidencePanel
              prediction={prediction}
              onOpenDrawer={handleOpenEvidence}
            />
          </div>
          <aside className="review-column">
            <BriefCard
              predictionId={predictionId}
              onSelectEvidence={handleOpenEvidence}
            />
            <CaseWorkflow predictionId={predictionId} />
          </aside>
        </div>
      )}

      {prediction && (
        <EvidenceDrawer
          open={drawerOpen}
          close={() => setDrawerOpen(false)}
          riskFactors={prediction.risk_factors}
          snapshotId={prediction.feature_snapshot_id}
          selectedEvidenceId={selectedEvidenceId}
        />
      )}
    </div>
  );
}
