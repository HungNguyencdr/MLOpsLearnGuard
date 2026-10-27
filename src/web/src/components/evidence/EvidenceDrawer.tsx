"use client";

import React from "react";
import { Icon } from "@/components/common/Icon";
import { RiskFactor } from "@/lib/types";

export const FEATURE_INFO: Record<string, { label: string; tableSource: string; unit: string }> = {
  vle_clicks_days_0_27: {
    label: "Tổng lượt tương tác LMS",
    tableSource: "studentVle · sum_click · ngày 0–27",
    unit: "lượt",
  },
  vle_active_days_0_27: {
    label: "Số ngày hoạt động trên LMS",
    tableSource: "feature snapshot · active_days_0_27",
    unit: "/ 28 ngày",
  },
  vle_clicks_week_1: {
    label: "Lượt tương tác tuần 1",
    tableSource: "studentVle · clicks ngày 0–6",
    unit: "lượt",
  },
  vle_clicks_week_2: {
    label: "Lượt tương tác tuần 2",
    tableSource: "studentVle · clicks ngày 7–13",
    unit: "lượt",
  },
  vle_clicks_week_3: {
    label: "Lượt tương tác tuần 3",
    tableSource: "studentVle · clicks ngày 14–20",
    unit: "lượt",
  },
  vle_clicks_week_4: {
    label: "Lượt tương tác tuần 4",
    tableSource: "studentVle · clicks ngày 21–27",
    unit: "lượt",
  },
};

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
            <h2>Nguồn tín hiệu học tập</h2>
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
            const info = FEATURE_INFO[rf.feature] || {
              label: rf.feature,
              tableSource: `evidence_id: ${rf.evidence_id}`,
              unit: "",
            };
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
            Các tín hiệu cho biết mức đóng góp vào dự báo của mô hình (SHAP), không chứng minh nguyên nhân của người học. Dữ liệu sau ngày 27 không được sử dụng.
          </p>
        </div>
      </aside>
    </div>
  );
};
