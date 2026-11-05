"use client";

import { useEffect, useState } from "react";
import type { CaseDecision, Intervention, RiskPrediction } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";
import { Icon } from "@/components/common/Icon";

export function InterventionTimeline({
  latestDecision,
  history = [],
  prediction,
  interventions,
  onSaved,
  isModal = false,
  onClose,
}: {
  latestDecision: CaseDecision | null;
  history?: CaseDecision[];
  prediction?: RiskPrediction | null;
  interventions: Intervention[];
  onSaved: () => Promise<void>;
  isModal?: boolean;
  onClose?: () => void;
}) {
  const [action, setAction] = useState("");
  const [owner, setOwner] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  // Handle Escape key to close modal
  useEffect(() => {
    if (!isModal || !onClose) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isModal, onClose]);

  async function addIntervention() {
    if (!latestDecision || !action.trim() || !owner.trim()) {
      setMessage("Cần nhập hành động và người thực hiện.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await requestJson(
        `/api/case-decisions/${encodeURIComponent(latestDecision.decision_id)}/interventions`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: action.trim(), owner: owner.trim() }),
        }
      );
      setAction("");
      await onSaved();
      setMessage("Đã tạo hành động hỗ trợ.");
    } catch (cause) {
      setMessage(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function addFollowUp(interventionId: string) {
    const note = notes[interventionId]?.trim();
    if (!note) {
      setMessage("Cần nhập ghi chú theo dõi.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await requestJson(
        `/api/interventions/${encodeURIComponent(interventionId)}/follow-ups`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ note }),
        }
      );
      setNotes((current) => ({ ...current, [interventionId]: "" }));
      await onSaved();
      setMessage("Đã lưu ghi chú theo dõi.");
    } catch (cause) {
      setMessage(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  const isOverThreshold =
    prediction?.predicted_label === 1 ||
    (prediction?.risk_score != null &&
      prediction.threshold != null &&
      prediction.risk_score >= prediction.threshold);

  const studentId = prediction?.student_key?.id_student || "";

  const content = (
    <div className="timeline-content">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "16px", color: "var(--ink, #0f172a)" }}>
            Lịch sử theo dõi & can thiệp
          </h2>
          {studentId && (
            <small style={{ color: "var(--muted)", fontSize: "12px" }}>
              Hồ sơ sinh viên: <b>{studentId}</b>
            </small>
          )}
        </div>
        {isModal && onClose && (
          <button
            type="button"
            className="icon-button"
            onClick={onClose}
            aria-label="Đóng cửa sổ lịch sử"
            style={{
              background: "transparent",
              border: "none",
              cursor: "pointer",
              padding: "6px",
              color: "var(--muted)",
              borderRadius: "6px",
              display: "flex",
              alignItems: "center",
            }}
          >
            <Icon name="close" size={20} />
          </button>
        )}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "12px", marginBottom: "16px" }}>
        {/* Milestone: Vượt ngưỡng rủi ro của sinh viên */}
        {isOverThreshold && (
          <div
            style={{
              padding: "12px 14px",
              background: "rgba(239, 68, 68, 0.06)",
              border: "1px solid rgba(239, 68, 68, 0.25)",
              borderRadius: "10px",
              fontSize: "12px",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
              <b style={{ color: "#dc2626", display: "flex", alignItems: "center", gap: "6px" }}>
                ⚠️ Hệ thống phát hiện vượt ngưỡng rủi ro
              </b>
              <small style={{ color: "var(--muted)" }}>Snapshot ngày {prediction?.cutoff_day || 27}</small>
            </div>
            <p style={{ margin: 0, color: "var(--ink, #334155)", fontSize: "12px", lineHeight: 1.45 }}>
              Điểm rủi ro <b>{Math.round((prediction?.risk_score || 0) * 100)}%</b> (Vượt ngưỡng quy định {Math.round((prediction?.threshold || 0) * 100)}%). Cần cố vấn theo dõi và can thiệp kịp thời.
            </p>
          </div>
        )}

        {/* List of decisions in history */}
        {history.map((dec) => {
          const isMonitor = dec.disposition === "monitor";
          const isIntervene = dec.disposition === "intervene";
          const badgeText = isMonitor ? "Đang theo dõi" : isIntervene ? "Cần can thiệp" : "Đã đóng";
          const badgeColor = isMonitor ? "#0284c7" : isIntervene ? "#d97706" : "#64748b";
          const dateStr = dec.created_at ? new Date(dec.created_at).toLocaleDateString("vi-VN") : "Hôm nay";

          return (
            <div
              key={dec.decision_id}
              style={{
                padding: "12px 14px",
                background: "var(--surface-sunken, #f8fafc)",
                border: "1px solid var(--border-subtle, #e2e8f0)",
                borderRadius: "10px",
                fontSize: "12px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                <span style={{ fontWeight: 700, color: badgeColor, textTransform: "uppercase", fontSize: "11px" }}>
                  ● {badgeText}
                </span>
                <small style={{ color: "var(--muted)" }}>{dateStr}</small>
              </div>
              <p style={{ margin: "2px 0 6px 0", color: "var(--ink, #1e293b)", fontWeight: 500, lineHeight: 1.45 }}>
                {dec.reason}
              </p>
              <div style={{ fontSize: "11px", color: "var(--muted)" }}>
                Người thực hiện: <b>{dec.action_owner || dec.actor_id || "Cố vấn học tập"}</b>
                {dec.follow_up_day && ` · Lịch theo dõi: ${dec.follow_up_day}`}
              </div>
            </div>
          );
        })}

        {history.length === 0 && !isOverThreshold && (
          <p style={{ fontSize: "12px", color: "var(--muted)", margin: "8px 0" }}>
            Chưa có ghi nhận theo dõi hoặc can thiệp nào cho sinh viên này.
          </p>
        )}
      </div>

      {/* Form tạo can thiệp khi có quyết định intervene */}
      {latestDecision?.disposition === "intervene" && (
        <div className="timeline-form" style={{ marginTop: "14px" }}>
          <b>Tạo hành động hỗ trợ</b>
          <input
            className="field-input"
            aria-label="Hành động hỗ trợ"
            value={action}
            onChange={(event) => setAction(event.target.value)}
            placeholder="Hành động hỗ trợ"
          />
          <input
            className="field-input"
            aria-label="Người thực hiện"
            value={owner}
            onChange={(event) => setOwner(event.target.value)}
            placeholder="Người thực hiện"
          />
          <button className="primary" disabled={busy} onClick={addIntervention}>
            Tạo can thiệp
          </button>
        </div>
      )}

      {/* Interventions list & follow-up */}
      {interventions.map((item) => (
        <div className="timeline-item" key={item.intervention_id} style={{ marginTop: "12px" }}>
          <span />
          <div>
            <b>{item.action}</b>
            <small>
              {item.owner} · {item.status}
            </small>
            {item.follow_ups?.map((follow) => (
              <p className="follow-up" key={follow.follow_up_id}>
                {follow.note} · {new Date(follow.created_at).toLocaleDateString("vi-VN")}
              </p>
            ))}
            <div className="timeline-form">
              <input
                className="field-input"
                aria-label={`Ghi chú theo dõi cho ${item.action}`}
                value={notes[item.intervention_id] || ""}
                onChange={(event) =>
                  setNotes((current) => ({
                    ...current,
                    [item.intervention_id]: event.target.value,
                  }))
                }
                placeholder="Ghi chú follow-up"
              />
              <button
                className="secondary"
                disabled={busy}
                onClick={() => addFollowUp(item.intervention_id)}
              >
                Lưu follow-up
              </button>
            </div>
          </div>
        </div>
      ))}

      {message && (
        <p className="ui-message" role="status">
          {message}
        </p>
      )}
    </div>
  );

  if (isModal) {
    return (
      <div
        className="history-modal-backdrop"
        onClick={onClose}
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          background: "rgba(15, 23, 42, 0.55)",
          backdropFilter: "blur(6px)",
          WebkitBackdropFilter: "blur(6px)",
          zIndex: 1040,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "20px",
        }}
      >
        <div
          className="history-modal-card"
          onClick={(e) => e.stopPropagation()}
          style={{
            background: "#ffffff",
            borderRadius: "16px",
            maxWidth: "680px",
            width: "100%",
            maxHeight: "85vh",
            overflowY: "auto",
            boxShadow: "0 24px 48px rgba(15, 23, 42, 0.25)",
            border: "1px solid rgba(255, 255, 255, 0.3)",
            padding: "24px",
            position: "relative",
          }}
        >
          {content}
        </div>
      </div>
    );
  }

  return <section className="timeline-card">{content}</section>;
}
