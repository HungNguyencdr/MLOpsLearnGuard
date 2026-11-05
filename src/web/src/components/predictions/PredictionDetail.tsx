"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import type { RiskPrediction } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";
import { StatusBadge } from "@/components/StatusBadge";
import { PredictionSummary } from "./PredictionSummary";
import { EvidencePanel } from "./EvidencePanel";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { BriefCard } from "@/components/brief/BriefCard";
import { CaseWorkflow } from "@/components/cases/CaseWorkflow";
import { StudentChat } from "@/components/cases/StudentChat";

export function PredictionDetail({ predictionId }: { predictionId: string }) {
  const [prediction, setPrediction] = useState<RiskPrediction | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | undefined>(undefined);
  const [chatOpen, setChatOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const chatCloseRef = useRef<() => void>(() => {});

  useEffect(() => {
    chatCloseRef.current = () => setChatOpen(false);
  }, []);

  // Handle Escape key to close Chat
  useEffect(() => {
    if (!chatOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        chatCloseRef.current();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [chatOpen]);

  const handleRecord = async () => {
    setIsRecording(true);
    try {
      await requestJson(`/api/predictions/${encodeURIComponent(predictionId)}/case-decisions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          disposition: "monitor",
          reason: "Cố vấn ghi nhận can thiệp và đưa vào danh sách theo dõi",
          action_owner: "Cố vấn học tập",
          follow_up_day: "Đang theo dõi tiến độ tuần này",
        }),
      });
      setRefreshKey((k) => k + 1);
    } catch (cause) {
      alert(errorMessage(cause));
    } finally {
      setIsRecording(false);
    }
  };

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
        <div className={`detail-main-layout ${chatOpen ? "has-chat-panel" : ""}`}>
          <div className="detail-grid">
            <div>
              <PredictionSummary
                prediction={prediction}
                onOpenChat={() => setChatOpen((prev) => !prev)}
                onOpenHistory={() => setHistoryOpen(true)}
                chatOpen={chatOpen}
                onRecordIntervention={handleRecord}
                isRecording={isRecording}
              />
              <BriefCard
                predictionId={predictionId}
                onSelectEvidence={handleOpenEvidence}
              />
              <CaseWorkflow
                predictionId={predictionId}
                prediction={prediction}
                historyOpen={historyOpen}
                onCloseHistory={() => setHistoryOpen(false)}
                refreshTrigger={refreshKey}
              />
            </div>
            <aside className="review-column">
              <EvidencePanel
                prediction={prediction}
                onOpenDrawer={handleOpenEvidence}
              />
            </aside>
          </div>

          {chatOpen && (
            <>
              <div
                className="chat-backdrop"
                onClick={() => setChatOpen(false)}
                aria-hidden="true"
              />
              <aside
                className="chat-dock-panel"
                role="complementary"
                aria-label="Trao đổi với sinh viên"
              >
                <StudentChat
                  studentId={prediction.student_key.id_student}
                  studentName={prediction.student_key.id_student}
                  onClose={() => setChatOpen(false)}
                />
              </aside>
            </>
          )}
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
