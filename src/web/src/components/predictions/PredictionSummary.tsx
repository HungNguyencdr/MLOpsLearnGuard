import type { RiskPrediction } from "@/lib/types";
import { riskPercent } from "@/lib/presentation";
import { StatusBadge } from "@/components/StatusBadge";
import { Icon } from "@/components/common/Icon";

export function PredictionSummary({ prediction }: { prediction: RiskPrediction }) {
  const { student_key: student } = prediction;
  const flagged = prediction.predicted_label === 1;
  return <>
    <section className="profile-card"><div className="profile-main"><div className="avatar large">SV</div><div><div className="eyebrow">{student.id_student} · {student.code_module} | {student.code_presentation}</div><h1>Sinh viên {student.id_student}</h1><p>Dữ liệu đến hết ngày {prediction.cutoff_day}</p></div></div>
      <StatusBadge tone={flagged ? "danger" : "success"}>{flagged ? "Vượt ngưỡng" : "Dưới ngưỡng"}</StatusBadge>
    </section>
    <section className="risk-panel"><div className="risk-score"><span>Điểm rủi ro mô hình</span><strong>{Math.round((prediction.risk_score || 0) * 100)}<small>/100</small></strong><p>Ngưỡng gắn cờ: <b>{riskPercent(prediction.threshold)}</b> · {prediction.model_version}</p></div>
      <div className="risk-viz"><div><span style={{ width: riskPercent(prediction.risk_score) }} /><i style={{ left: riskPercent(prediction.threshold) }} /></div><div><small>0%</small><small>Ngưỡng {riskPercent(prediction.threshold)}</small><small>100%</small></div></div>
      <div className="prediction-note"><Icon name="alert" size={16} /><span>Đây là ước lượng từ mô hình, không phải kết luận về kết quả học tập của sinh viên.</span></div>
    </section>
  </>;
}
