import type { RiskPrediction } from "@/lib/types";
import { riskPercent } from "@/lib/presentation";
import { StatusBadge } from "@/components/StatusBadge";
import { Icon } from "@/components/common/Icon";

export function PredictionSummary({ prediction }: { prediction: RiskPrediction }) {
  const { student_key: student } = prediction;
  const flagged = prediction.predicted_label === 1;

  return (
    <>
      <section className="profile-card">
        <div className="profile-main">
          <div className="avatar large">SV</div>
          <div>
            <div className="eyebrow">
              {student.id_student} · {student.code_module} | {student.code_presentation}
            </div>
            <h1>Sinh viên {student.id_student}</h1>
            <p>Dữ liệu quan sát đến hết ngày {prediction.cutoff_day}</p>
          </div>
        </div>
        <StatusBadge tone={flagged ? "danger" : "success"}>
          {flagged ? "Vượt ngưỡng" : "Dưới ngưỡng"}
        </StatusBadge>
      </section>

      <section className="risk-panel">
        <div className="risk-score">
          <span>Điểm rủi ro mô hình</span>
          <strong>
            {Math.round((prediction.risk_score || 0) * 100)}
            <small>/100</small>
          </strong>
          <p>
            Ngưỡng gắn cờ hỗ trợ: <b>{riskPercent(prediction.threshold)}</b>
          </p>
        </div>

        <div className="risk-viz">
          <div>
            <span style={{ width: riskPercent(prediction.risk_score) }} />
            <i style={{ left: riskPercent(prediction.threshold) }} />
          </div>
          <div>
            <small>0%</small>
            <small>Ngưỡng {riskPercent(prediction.threshold)}</small>
            <small>100%</small>
          </div>
        </div>

        <div className="prediction-note">
          <Icon name="alert" size={16} />
          <span>
            Đây là ước lượng xác suất từ mô hình ML, không phải kết luận về năng lực hay kết quả học tập của sinh viên.
          </span>
        </div>

        {/* Expandable Technical Metadata */}
        <details
          style={{
            marginTop: "12px",
            fontSize: "12px",
            color: "var(--muted)",
            borderTop: "1px dashed var(--border-subtle, #e2e8f0)",
            paddingTop: "8px",
          }}
        >
          <summary style={{ cursor: "pointer", userSelect: "none", fontWeight: 500 }}>
            Thông số kỹ thuật mô hình
          </summary>
          <div
            style={{
              marginTop: "6px",
              padding: "8px 10px",
              background: "var(--surface-sunken, #f8fafc)",
              borderRadius: "4px",
              display: "flex",
              flexDirection: "column",
              gap: "4px",
              fontSize: "11px",
              fontFamily: "var(--font-mono, monospace)",
            }}
          >
            <div>Phiên bản mô hình: <code>{prediction.model_version}</code></div>
            <div>Mã trích xuất (Snapshot): <code>{prediction.feature_snapshot_id}</code></div>
            <div>Mốc dữ liệu (Cutoff): 28 ngày đầu (ngày 0–27)</div>
          </div>
        </details>
      </section>
    </>
  );
}
