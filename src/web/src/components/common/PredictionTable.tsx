import Link from "next/link";
import type { PredictionSummaryItem } from "@/lib/types";
import { predictionLabel, riskPercent } from "@/lib/presentation";
import { StatusBadge } from "@/components/StatusBadge";

export function PredictionTable({ items, compact = false }: {
  items: PredictionSummaryItem[];
  compact?: boolean;
}) {
  if (!items.length) return <div className="empty-state"><b>Chưa có hồ sơ phù hợp</b><span>Thử đổi bộ lọc hoặc học phần.</span></div>;
  return <div className="table-wrap"><table>
    <thead><tr><th>Sinh viên</th>{!compact && <th>Học phần</th>}<th>Điểm rủi ro</th><th>Trạng thái</th><th>Brief</th><th></th></tr></thead>
    <tbody>{items.map((item) => <tr key={item.prediction_id}>
      <td><div className="student-name"><div className="mini-avatar">SV</div><div><b>Sinh viên {item.student_key.id_student}</b><span>{item.is_demo ? "SYNTHETIC DEMO" : item.student_key.id_student}</span></div></div></td>
      {!compact && <td><span className="course">{item.student_key.code_module} · {item.student_key.code_presentation}</span></td>}
      <td>{riskPercent(item.risk_score)}</td>
      <td><StatusBadge tone={item.status !== "READY" ? "neutral" : item.predicted_label === 1 ? "danger" : "success"}>{predictionLabel(item)}</StatusBadge></td>
      <td>{item.brief_status || "Chưa tạo"}</td>
      <td><Link className="secondary" href={`/students/${encodeURIComponent(item.prediction_id)}`}>Xem hồ sơ</Link></td>
    </tr>)}</tbody>
  </table></div>;
}
