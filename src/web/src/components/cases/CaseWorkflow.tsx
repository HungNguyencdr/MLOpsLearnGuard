"use client";

import { useCallback, useEffect, useState } from "react";
import type { CaseDecision, Intervention, RiskPrediction } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";
import { CaseDecisionCard } from "./CaseDecisionCard";
import { InterventionTimeline } from "./InterventionTimeline";
import { StudentChat } from "./StudentChat";

export function CaseWorkflow({
  predictionId,
  prediction,
  chatOpen = false,
  onCloseChat,
  historyOpen,
  onCloseHistory,
  refreshTrigger,
  onDecisionsLoaded,
}: {
  predictionId: string;
  prediction?: RiskPrediction | null;
  chatOpen?: boolean;
  onCloseChat?: () => void;
  historyOpen?: boolean;
  onCloseHistory?: () => void;
  refreshTrigger?: number;
  onDecisionsLoaded?: (decisions: CaseDecision[]) => void;
}) {
  const [history, setHistory] = useState<CaseDecision[]>([]);
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [error, setError] = useState("");
  const [chatBusy, setChatBusy] = useState(false);

  const reload = useCallback(async () => {
    try {
      const [decisions, actions] = await Promise.all([
        requestJson<{ items: CaseDecision[] }>(
          `/api/predictions/${encodeURIComponent(predictionId)}/case-decisions`
        ),
        requestJson<{ items: Intervention[] }>(
          `/api/predictions/${encodeURIComponent(predictionId)}/interventions`
        ),
      ]);
      setHistory(decisions.items);
      setInterventions(actions.items);
      setError("");
      onDecisionsLoaded?.(decisions.items);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }, [predictionId, onDecisionsLoaded]);

  useEffect(() => {
    void reload();
  }, [reload, refreshTrigger]);

  const handleRecordIntervention = async (_channel: "chat" | "email", summaryText: string) => {
    setChatBusy(true);
    setError("");
    try {
      await requestJson(`/api/predictions/${encodeURIComponent(predictionId)}/case-decisions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          disposition: "monitor",
          reason: summaryText,
          action_owner: "Cố vấn học tập",
          follow_up_day: "Đang theo dõi tiến độ tuần này",
        }),
      });
      await reload();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setChatBusy(false);
    }
  };

  const studentId = prediction?.student_key?.id_student || predictionId;

  return (
    <>
      {error && (
        <p className="ui-message" role="alert">
          {error}
        </p>
      )}

      {/* Giao diện Chat & Trao đổi với sinh viên: hiển thị khung chat nhỏ góc dưới bên phải khi bật */}
      {chatOpen && (
        <StudentChat
          studentId={studentId}
          studentName={studentId}
          onRecordIntervention={handleRecordIntervention}
          busy={chatBusy}
          isFloating={true}
          onClose={onCloseChat}
        />
      )}

      {/* Lịch sử theo dõi & can thiệp: hiển thị modal giữa màn hình có blur background khi bật, hoặc inline khi kiểm thử standalone */}
      {historyOpen === true && (
        <InterventionTimeline
          latestDecision={history[0] || null}
          history={history}
          prediction={prediction}
          interventions={interventions}
          onSaved={reload}
          isModal={true}
          onClose={onCloseHistory}
        />
      )}
      {historyOpen === undefined && (
        <InterventionTimeline
          latestDecision={history[0] || null}
          history={history}
          prediction={prediction}
          interventions={interventions}
          onSaved={reload}
          isModal={false}
        />
      )}

      {/* Thẻ ghi nhận quyết định xử lý hồ sơ */}
      <CaseDecisionCard
        predictionId={predictionId}
        history={history}
        onSaved={reload}
      />
    </>
  );
}
