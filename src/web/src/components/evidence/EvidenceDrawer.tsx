"use client";

import React from "react";
import { Icon } from "@/components/common/Icon";
import { RiskFactor } from "@/lib/types";
import { featureLabels } from "@/lib/presentation";

function featureSource(feature: string): string {
  if (feature.startsWith("vle_")) return "studentVle + vle · ngày 0–27";
  if (feature.startsWith("assess_")) return "studentAssessment + assessments · nộp ngày 0–27";
  if (feature === "date_registration") return "studentRegistration";
  return "studentInfo";
}

export interface EvidenceDrawerProps {
  open: boolean;
  close: () => void;
  riskFactors?: RiskFactor[];
  snapshotId?: string;
}

export const EvidenceDrawer: React.FC<EvidenceDrawerProps> = ({
  open,
  close,
  riskFactors = [],
  snapshotId,
}) => {
  if (!open) return null;

  return (
    <div className="drawer-overlay" onClick={close}>
      <aside className="evidence-drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head">
          <div>
            <div className="eyebrow">EVIDENCE · NGÀY 0–27</div>
            <h2>Nguồn dữ liệu dự báo</h2>
            {snapshotId && (
              <p style={{ fontSize: "9px", color: "var(--muted)", marginTop: "4px" }}>
                Snapshot: <code>{snapshotId}</code>
              </p>
            )}
          </div>
          <button className="icon-button" onClick={close} aria-label="Đóng bảng nguồn">
            <Icon name="close" size={18} />
          </button>
        </div>

        {riskFactors.length === 0 ? (
          <div style={{ padding: "30px 0", textAlign: "center", color: "var(--muted)", fontSize: "11px" }}>
            Không có yếu tố rủi ro bổ sung nào được ghi nhận.
          </div>
        ) : (
          riskFactors.map((rf, idx) => {
            const info = { label: featureLabels[rf.feature] || rf.feature,
              tableSource: featureSource(rf.feature), unit: "" };
            const padIdx = String(idx + 1).padStart(2, "0");
            const shapDir = rf.shap_value > 0 ? "↑ Tăng nguy cơ" : "↓ Giảm nguy cơ";
            const shapTone = rf.shap_value > 0 ? "var(--red)" : "var(--green)";

            return (
              <div className="source-card" key={rf.evidence_id || `${rf.feature}-${idx}`}>
                <span>{padIdx}</span>
                <div>
                  <b>{info.label}</b>
                  <p>{info.tableSource}</p>
                  <div style={{ display: "flex", gap: "8px", alignItems: "center", marginTop: "4px" }}>
                    <code>
                      {rf.observed_value} {info.unit}
                    </code>
                    <span style={{ fontSize: "8px", color: shapTone, fontWeight: 700 }}>
                      SHAP: {rf.shap_value > 0 ? `+${rf.shap_value.toFixed(3)}` : rf.shap_value.toFixed(3)} ({shapDir})
                    </span>
                  </div>
                </div>
              </div>
            );
          })
        )}

        <div className="limitation">
          <Icon name="alert" size={18} />
          <p>
            <b>Giới hạn diễn giải</b>
            Các tín hiệu mô tả đóng góp vào dự báo của mô hình (SHAP), không chứng minh nguyên nhân. Điểm bài tập chưa có thời điểm công bố trong OULAD nên có nguy cơ temporal leakage.
          </p>
        </div>
      </aside>
    </div>
  );
};
