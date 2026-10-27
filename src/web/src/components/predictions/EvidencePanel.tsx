"use client";

import { useState } from "react";
import type { RiskPrediction } from "@/lib/types";
import { featureLabel } from "@/lib/presentation";
import { Icon } from "@/components/common/Icon";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";

export function EvidencePanel({ prediction }: { prediction: RiskPrediction }) {
  const [open, setOpen] = useState(false);
  return <><section className="panel evidence-panel"><div className="panel-head"><div><h2>Tín hiệu học tập nổi bật</h2><p>Yếu tố đóng góp vào dự báo, không chứng minh nguyên nhân.</p></div><button className="secondary" onClick={() => setOpen(true)}><Icon name="eye" size={16} /> Xem nguồn</button></div>
    {prediction.risk_factors.length ? prediction.risk_factors.slice(0, 3).map((factor, index) => <div className="signal" key={factor.evidence_id}><span>0{index + 1}</span><div><b>{featureLabel(factor)}</b><small>{factor.shap_value >= 0 ? "Đóng góp tăng điểm rủi ro" : "Đóng góp giảm điểm rủi ro"}</small></div><strong>{factor.observed_value ?? "—"}</strong></div>) : <div className="empty-state">Chưa có yếu tố giải thích cho dự báo này.</div>}
    {prediction.limitations.length > 0 && <div className="limitation"><Icon name="alert" size={16} /><p><b>Giới hạn dữ liệu</b>{prediction.limitations.join(" · ")}</p></div>}
  </section><EvidenceDrawer open={open} close={() => setOpen(false)} riskFactors={prediction.risk_factors} snapshotId={prediction.feature_snapshot_id} /></>;
}
