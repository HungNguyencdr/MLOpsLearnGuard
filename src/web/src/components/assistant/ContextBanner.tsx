"use client";

import React, { useState } from "react";
import { AssistantContext } from "@/types/assistant";

export interface ContextBannerProps {
  context: AssistantContext;
  onChangeContext?: (newContext: AssistantContext) => void;
  onToggleSidebar?: () => void;
}

export const ContextBanner: React.FC<ContextBannerProps> = ({
  context,
  onChangeContext,
  onToggleSidebar,
}) => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editStudentId, setEditStudentId] = useState(context.student_id);
  const [editModule, setEditModule] = useState(context.module_code);
  const [editPresentation, setEditPresentation] = useState(context.presentation_code);
  const [editRiskScore, setEditRiskScore] = useState(context.risk_score.toString());

  const isHighRisk = context.risk_score >= context.threshold;
  const riskPercentage = (context.risk_score * 100).toFixed(1);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    const parsedRisk = parseFloat(editRiskScore) || context.risk_score;
    onChangeContext?.({
      ...context,
      student_id: editStudentId.trim() || context.student_id,
      module_code: editModule.trim() || context.module_code,
      presentation_code: editPresentation.trim() || context.presentation_code,
      risk_score: parsedRisk,
    });
    setIsModalOpen(false);
  };

  return (
    <>
      <div className="assistant-context-banner">
        <div className="banner-chips">
          {onToggleSidebar && (
            <button
              type="button"
              onClick={onToggleSidebar}
              className="sidebar-toggle-btn"
              aria-label="Mở danh sách hội thoại"
            >
              <svg
                aria-hidden="true"
                width={16}
                height={16}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
          )}

          <div className="context-title">
            <span className="pulse-dot" />
            <span>Ngữ cảnh tra cứu:</span>
          </div>

          <div className="chip chip-student">
            <span>SV {context.student_id}</span>
          </div>

          <div className="chip chip-course">
            <span>{context.module_code} · {context.presentation_code}</span>
          </div>

          <div className={`chip ${isHighRisk ? "chip-risk-high" : "chip-risk-low"}`}>
            <span>Rủi ro: {riskPercentage}%</span>
            <span>({isHighRisk ? "Cao" : "Thấp"})</span>
          </div>

          <div className="chip chip-cutoff">
            <span>⏱️ Cutoff: Ngày {context.cutoff_day}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="change-context-btn"
        >
          <span>🔄</span>
          <span>Đổi ngữ cảnh</span>
        </button>
      </div>

      {/* Change Context Modal */}
      {isModalOpen && (
        <div className="modal-overlay">
          <div className="context-modal-box">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "14px" }}>
              <h3 style={{ margin: 0 }}>Thay đổi Ngữ cảnh Tra cứu AI</h3>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                style={{ background: "transparent", border: "none", cursor: "pointer", color: "var(--muted)" }}
                aria-label="Đóng hộp thoại"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div>
                <label className="field-label" htmlFor="student-id-input">
                  Mã Sinh viên (Student ID)
                </label>
                <input
                  id="student-id-input"
                  type="text"
                  className="field-input"
                  value={editStudentId}
                  onChange={(e) => setEditStudentId(e.target.value)}
                  placeholder="Ví dụ: 2065691"
                  required
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                <div>
                  <label className="field-label" htmlFor="module-input">
                    Mã Học phần
                  </label>
                  <input
                    id="module-input"
                    type="text"
                    className="field-input"
                    value={editModule}
                    onChange={(e) => setEditModule(e.target.value)}
                    placeholder="AAA"
                  />
                </div>

                <div>
                  <label className="field-label" htmlFor="presentation-input">
                    Kỳ học
                  </label>
                  <input
                    id="presentation-input"
                    type="text"
                    className="field-input"
                    value={editPresentation}
                    onChange={(e) => setEditPresentation(e.target.value)}
                    placeholder="2013J"
                  />
                </div>
              </div>

              <div>
                <label className="field-label" htmlFor="risk-score-input">
                  Điểm rủi ro mô hình (0.00 – 1.00)
                </label>
                <input
                  id="risk-score-input"
                  type="number"
                  step="any"
                  min="0"
                  max="1"
                  className="field-input"
                  value={editRiskScore}
                  onChange={(e) => setEditRiskScore(e.target.value)}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "14px" }}>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setIsModalOpen(false)}
                >
                  Hủy
                </button>
                <button type="submit" className="primary">
                  Áp dụng ngữ cảnh
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
};
