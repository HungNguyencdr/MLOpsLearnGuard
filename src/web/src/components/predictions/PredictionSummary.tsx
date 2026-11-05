import { useState } from "react";
import type { RiskPrediction } from "@/lib/types";
import { riskPercent } from "@/lib/presentation";

export function PredictionSummary({
  prediction,
  onOpenChat,
  onOpenHistory,
  chatOpen = false,
  onRecordIntervention,
  isRecording = false,
}: {
  prediction: RiskPrediction;
  onOpenChat?: () => void;
  onOpenHistory?: () => void;
  chatOpen?: boolean;
  onRecordIntervention?: () => Promise<void> | void;
  isRecording?: boolean;
}) {
  const { student_key: student } = prediction;
  const scorePercent = Math.round((prediction.risk_score || 0) * 100);
  const [justRecorded, setJustRecorded] = useState(false);

  const handleRecordClick = async () => {
    if (!onRecordIntervention || isRecording || justRecorded) return;
    try {
      await onRecordIntervention();
      setJustRecorded(true);
      setTimeout(() => {
        setJustRecorded(false);
      }, 2500);
    } catch {
      // Handled by parent
    }
  };

  return (
    <>
      <section className="profile-card" style={{ position: "relative", display: "flex", alignItems: "center", gap: "18px", padding: "18px 20px" }}>
        {/* AAA | 2013J không in đậm, hiển thị ở góc trên bên phải khung */}
        <div style={{ position: "absolute", top: "18px", right: "20px", fontSize: "14px", fontWeight: 400, color: "var(--muted, #64748b)" }}>
          {student.code_module} | {student.code_presentation}
        </div>

        {/* Avatar hiển thị ở bên trái của khung */}
        <div
          className="avatar large"
          style={{
            width: "56px",
            height: "56px",
            borderRadius: "50%",
            background: "linear-gradient(135deg, #e0e7ff 0%, #c7d2fe 100%)",
            color: "#3730a3",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            border: "2px solid #ffffff",
            boxShadow: "0 2px 8px rgba(0, 0, 0, 0.08)",
            flexShrink: 0,
          }}
          aria-label={`Ảnh đại diện sinh viên ${student.id_student}`}
        >
          <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
            <circle cx="12" cy="7" r="4" />
          </svg>
        </div>

        {/* Nội dung bên phải của avatar: Chỉ để mã sinh viên ở trên, cụm nút ở dưới */}
        <div style={{ display: "flex", flexDirection: "column", gap: "10px", flex: 1, minWidth: 0 }}>
          {/* Chỉ để mã sinh viên (vd: 2065691) */}
          <div>
            <h1 style={{ margin: 0, fontSize: "24px", fontWeight: 800 }}>
              {student.id_student}
            </h1>
          </div>

          {/* Cụm nút ngang hàng nhau */}
          <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          {onOpenChat && (
            <button
              type="button"
              className={chatOpen ? "primary" : "secondary"}
              onClick={onOpenChat}
              style={{
                display: "inline-flex",
                alignItems: "center",
                fontSize: "13px",
                fontWeight: 600,
                padding: "8px 14px",
                cursor: "pointer",
                borderRadius: "8px",
                transition: "all 0.2s ease",
              }}
            >
              Chat với sinh viên
            </button>
          )}
          {onOpenHistory && (
            <button
              type="button"
              className="secondary"
              onClick={onOpenHistory}
              style={{
                display: "inline-flex",
                alignItems: "center",
                fontSize: "13px",
                fontWeight: 600,
                padding: "8px 14px",
                cursor: "pointer",
                borderRadius: "8px",
                transition: "all 0.2s ease",
              }}
            >
              Lịch sử theo dõi
            </button>
          )}
          {onRecordIntervention && (
            <button
              type="button"
              className={justRecorded ? "primary verified-btn" : "primary"}
              disabled={isRecording}
              onClick={handleRecordClick}
              style={{
                display: "inline-flex",
                alignItems: "center",
                fontSize: "13px",
                fontWeight: 600,
                padding: "8px 14px",
                cursor: isRecording ? "wait" : "pointer",
                borderRadius: "8px",
                transition: "all 0.25s ease",
              }}
            >
              {isRecording ? (
                "Đang ghi nhận…"
              ) : justRecorded ? (
                <>
                  <span className="verified-check">✓</span>
                  Đã ghi nhận theo dõi
                </>
              ) : (
                "Ghi nhận theo dõi"
              )}
            </button>
          )}
        </div>
      </div>
    </section>

      {prediction.risk_score !== null && (
        <section className="risk-panel">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "14px" }}>
            <div>
              <span style={{ fontSize: "14px", color: "#c3d6d1", fontWeight: 600, letterSpacing: "0.3px" }}>
                Điểm rủi ro
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: "4px" }}>
              <span style={{ fontSize: "40px", fontWeight: 800, color: "#ffffff", lineHeight: 1 }}>
                {scorePercent}%
              </span>
            </div>
          </div>

          <div className="risk-viz" style={{ marginTop: 0 }}>
            <div style={{ height: "10px", borderRadius: "8px", background: "rgba(255, 255, 255, 0.2)", position: "relative" }}>
              <span style={{ width: riskPercent(prediction.risk_score), height: "100%", borderRadius: "8px", background: "#f0b665", display: "block" }} />
              <i style={{ left: riskPercent(prediction.threshold), position: "absolute", top: "-4px", width: "3px", height: "18px", background: "#ffffff", borderRadius: "2px" }} />
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", color: "#ffffff", fontSize: "13px", fontWeight: 600, marginTop: "8px", background: "transparent", flexWrap: "wrap", gap: "4px" }}>
              <span style={{ color: "#ffffff", background: "transparent" }}>0%</span>
              <span style={{ color: "#ffffff", fontWeight: 700, background: "transparent" }}>Ngưỡng {riskPercent(prediction.threshold)}</span>
              <span style={{ color: "#ffffff", background: "transparent" }}>100%</span>
            </div>
            <p style={{ fontSize: "11px", color: "rgba(255, 255, 255, 0.75)", marginTop: "10px", lineHeight: 1.4 }}>
              Ước lượng xác suất rủi ro từ mô hình ML dựa trên dữ liệu học tập đến ngày 27.
            </p>
          </div>
        </section>
      )}
    </>
  );
}
