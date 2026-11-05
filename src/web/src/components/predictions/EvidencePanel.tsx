"use client";

import { useState } from "react";
import type { RiskFactor, RiskPrediction } from "@/lib/types";
import { featureLabel } from "@/lib/presentation";
import { Icon } from "@/components/common/Icon";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";

function formatObservedValue(val: number | string | null | undefined): string {
  if (val === null || val === undefined) return "—";
  return String(val);
}

function getDirectionLabel(factor: RiskFactor): string | null {
  if (factor.risk_direction === "increases_risk") return "Tăng rủi ro";
  if (factor.risk_direction === "decreases_risk") return "Giảm rủi ro";
  if (typeof factor.shap_value === "number") {
    if (factor.shap_value > 0) return "Tăng rủi ro";
    if (factor.shap_value < 0) return "Giảm rủi ro";
  }
  return null;
}

export function EvidencePanel({
  prediction,
  onOpenDrawer,
}: {
  prediction: RiskPrediction;
  onOpenDrawer?: (evidenceId?: string) => void;
}) {
  const [internalOpen, setInternalOpen] = useState(false);

  const handleOpen = (evidenceId?: string) => {
    if (onOpenDrawer) {
      onOpenDrawer(evidenceId);
    } else {
      setInternalOpen(true);
    }
  };

  const topFactors = prediction.risk_factors.slice(0, 3);

  return (
    <>
      <section className="panel evidence-panel" style={{ padding: "16px" }}>
        <div className="panel-head" style={{ marginBottom: "12px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <h2 style={{ fontSize: "16px", margin: 0 }}>Yếu tố dự báo nổi bật</h2>
          </div>
          <button
            type="button"
            className="secondary"
            onClick={() => handleOpen()}
            aria-label="Mở bảng nguồn dữ liệu chi tiết"
            style={{ padding: "5px 10px", fontSize: "12px", display: "inline-flex", alignItems: "center", gap: "6px" }}
          >
            <Icon name="eye" size={14} /> Xem nguồn
          </button>
        </div>

        {topFactors.length ? (
          <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            {topFactors.map((factor, index) => {
              const direction = getDirectionLabel(factor);
              const isIncrease = factor.risk_direction === "increases_risk" || (typeof factor.shap_value === "number" && factor.shap_value > 0);

              return (
                <button
                  type="button"
                  className="signal"
                  key={factor.evidence_id || index}
                  onClick={() => handleOpen(factor.evidence_id)}
                  aria-label={`Mở bằng chứng ${factor.evidence_id}`}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "8px 12px",
                    borderRadius: "8px",
                    border: "1px solid var(--line, #e2e8f0)",
                    background: "var(--surface, #ffffff)",
                    textAlign: "left",
                    cursor: "pointer",
                    gap: "12px",
                    width: "100%",
                    transition: "border-color 0.15s ease",
                  }}
                >
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: "12px", color: "var(--ink, #0f172a)", lineHeight: 1.3 }}>
                      {featureLabel(factor)}
                    </div>
                    {direction && (
                      <span
                        style={{
                          display: "inline-block",
                          fontSize: "11px",
                          fontWeight: 500,
                          color: isIncrease ? "#b91c1c" : "#15803d",
                          marginTop: "2px",
                        }}
                      >
                        {direction}
                      </span>
                    )}
                  </div>
                  <strong style={{ fontSize: "14px", fontWeight: 700, color: "var(--ink, #0f172a)", flexShrink: 0 }}>
                    {formatObservedValue(factor.observed_value)}
                  </strong>
                </button>
              );
            })}
          </div>
        ) : (
          <div className="empty-state" style={{ padding: "16px 0", fontSize: "13px" }}>
            Chưa có yếu tố giải thích cho dự báo này.
          </div>
        )}
      </section>

      {!onOpenDrawer && (
        <EvidenceDrawer
          open={internalOpen}
          close={() => setInternalOpen(false)}
          riskFactors={prediction.risk_factors}
          snapshotId={prediction.feature_snapshot_id}
        />
      )}
    </>
  );
}
