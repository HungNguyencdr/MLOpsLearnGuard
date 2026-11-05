"use client";

import React, { useEffect, useRef } from "react";
import { Icon } from "@/components/common/Icon";
import { RiskFactor } from "@/lib/types";
import { featureLabels } from "@/lib/presentation";

function featureSource(feature: string): string {
  if (feature.startsWith("vle_")) return "studentVle + vle · Ngày 0–27";
  if (feature.startsWith("assess_")) return "studentAssessment + assessments · Nộp ngày 0–27";
  if (feature === "date_registration") return "studentRegistration · Đăng ký học phần";
  return "studentInfo · Hồ sơ nhập học";
}

function featureUnit(feature: string): string {
  if (feature.includes("clicks") || feature.includes("click_")) return "lượt click";
  if (feature.includes("days") || feature.includes("date_")) return "ngày";
  if (feature.includes("count")) return "bài";
  if (feature.includes("score")) return "điểm";
  if (feature === "studied_credits") return "tín chỉ";
  if (feature === "num_of_prev_attempts") return "lần";
  return "";
}

export interface EvidenceDrawerProps {
  open: boolean;
  close: () => void;
  riskFactors?: RiskFactor[];
  snapshotId?: string;
  selectedEvidenceId?: string;
}

export const EvidenceDrawer: React.FC<EvidenceDrawerProps> = ({
  open,
  close,
  riskFactors = [],
  snapshotId,
  selectedEvidenceId,
}) => {
  const drawerRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef(close);

  useEffect(() => {
    closeRef.current = close;
  }, [close]);

  useEffect(() => {
    if (!open) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        closeRef.current();
      } else if (e.key === "Tab") {
        const focusable = drawerRef.current?.querySelectorAll<HTMLElement>(
          'button:not([disabled]), a[href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (!focusable?.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    closeButtonRef.current?.focus();
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, [open]);

  // Scroll to selected evidence if specified
  useEffect(() => {
    if (open && selectedEvidenceId) {
      const el = document.getElementById(`evidence-card-${selectedEvidenceId}`);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
  }, [open, selectedEvidenceId]);

  if (!open) return null;
  const hasUnknownCitation = Boolean(selectedEvidenceId && !riskFactors.some((factor) => factor.evidence_id === selectedEvidenceId));

  return (
    <div
      className="drawer-overlay"
      onClick={close}
      role="presentation"
    >
      <aside
        ref={drawerRef}
        className="evidence-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Chi tiết bằng chứng và nguồn dữ liệu"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="drawer-head">
          <div>
            <div className="eyebrow">EVIDENCE · NGÀY 0–27</div>
            <h2>Nguồn dữ liệu dự báo</h2>
            {snapshotId && (
              <p style={{ fontSize: "11px", color: "var(--muted)", marginTop: "4px" }}>
                Mã trích xuất (Snapshot): <code>{snapshotId}</code>
              </p>
            )}
          </div>
          <button
            ref={closeButtonRef}
            className="icon-button"
            onClick={close}
            aria-label="Đóng bảng nguồn (Phím Esc)"
            title="Đóng (Esc)"
          >
            <Icon name="close" size={18} />
          </button>
        </div>

        {selectedEvidenceId && !hasUnknownCitation && (
          <div
            style={{
              padding: "8px 12px",
              background: "rgba(59, 130, 246, 0.1)",
              border: "1px solid rgba(59, 130, 246, 0.3)",
              borderRadius: "6px",
              fontSize: "12px",
              color: "var(--accent, #2563eb)",
              display: "flex",
              alignItems: "center",
              gap: "6px",
              marginBottom: "8px",
            }}
          >
            <Icon name="spark" size={14} />
            <span>
              Đang mở bằng chứng từ Citation: <b>{selectedEvidenceId}</b>
            </span>
          </div>
        )}

        {hasUnknownCitation && (
          <p className="fallback-note" role="alert">
            Không tìm thấy bằng chứng {selectedEvidenceId} trong dự báo này. Vui lòng kiểm tra lại citation.
          </p>
        )}

        {riskFactors.length === 0 ? (
          <div style={{ padding: "30px 0", textAlign: "center", color: "var(--muted)", fontSize: "12px" }}>
            Không có yếu tố rủi ro bổ sung nào được ghi nhận.
          </div>
        ) : (
          riskFactors.map((rf, idx) => {
            const label = rf.feature_name_vi || featureLabels[rf.feature] || rf.feature;
            const tableSource = rf.source_table || featureSource(rf.feature);
            const unit = rf.unit || featureUnit(rf.feature);
            const padIdx = String(idx + 1).padStart(2, "0");
            const shapDir = rf.shap_value > 0 ? "↑ Tăng nguy cơ" : "↓ Giảm nguy cơ";
            const shapTone = rf.shap_value > 0 ? "var(--red)" : "var(--green)";
            const isSelected = selectedEvidenceId && rf.evidence_id === selectedEvidenceId;

            return (
              <div
                id={`evidence-card-${rf.evidence_id}`}
                className={`source-card ${isSelected ? "selected-evidence" : ""}`}
                key={rf.evidence_id || `${rf.feature}-${idx}`}
                style={
                  isSelected
                    ? {
                        borderColor: "var(--accent, #3b82f6)",
                        boxShadow: "0 0 0 2px rgba(59, 130, 246, 0.3)",
                        backgroundColor: "rgba(59, 130, 246, 0.04)",
                      }
                    : undefined
                }
              >
                <span>{padIdx}</span>
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                    <b>{label}</b>
                    {isSelected && (
                      <span
                        style={{
                          fontSize: "10px",
                          padding: "2px 6px",
                          background: "var(--accent, #3b82f6)",
                          color: "#fff",
                          borderRadius: "4px",
                          fontWeight: 600,
                        }}
                      >
                        Đang chọn
                      </span>
                    )}
                  </div>
                  <p style={{ fontSize: "12px", color: "var(--muted)", margin: "4px 0" }}>
                    Nguồn: {tableSource}
                  </p>
                  <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap", marginTop: "4px" }}>
                    <code style={{ fontSize: "12px", background: "var(--surface-sunken, #f1f5f9)", padding: "2px 6px", borderRadius: "4px" }}>
                      Giá trị: {rf.observed_value !== null ? `${rf.observed_value} ${unit}`.trim() : "—"}
                    </code>
                    <span style={{ fontSize: "11px", color: shapTone, fontWeight: 700 }}>
                      SHAP: {rf.shap_value > 0 ? `+${rf.shap_value.toFixed(3)}` : rf.shap_value.toFixed(3)} ({shapDir})
                    </span>
                    <span style={{ fontSize: "10px", color: "var(--muted)" }}>
                      ID: {rf.evidence_id}
                    </span>
                  </div>

                  {rf.temporal_leakage_warning && (
                    <div
                      style={{
                        marginTop: "8px",
                        padding: "6px 8px",
                        borderRadius: "4px",
                        background: "rgba(245, 158, 11, 0.1)",
                        border: "1px solid rgba(245, 158, 11, 0.3)",
                        color: "#b45309",
                        fontSize: "11px",
                        lineHeight: 1.4,
                      }}
                    >
                      <b>Cảnh báo rủi ro dữ liệu:</b> {rf.temporal_leakage_warning}
                    </div>
                  )}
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
