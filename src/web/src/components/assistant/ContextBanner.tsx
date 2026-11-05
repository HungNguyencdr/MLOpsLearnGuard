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
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 bg-slate-50 border-b border-slate-200 text-xs text-slate-700">
        <div className="flex items-center gap-2 flex-wrap">
          {onToggleSidebar && (
            <button
              type="button"
              onClick={onToggleSidebar}
              className="lg:hidden inline-flex items-center p-1.5 text-slate-600 hover:text-slate-900 hover:bg-slate-200 rounded-md"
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

          <div className="flex items-center gap-1.5 font-bold text-slate-900">
            <span className="w-2 h-2 rounded-full bg-emerald-600" />
            <span>Ngữ cảnh tra cứu:</span>
          </div>

          <div className="inline-flex items-center gap-1 px-2.5 py-1 bg-white border border-slate-200 rounded-md font-mono font-semibold text-slate-800">
            <span>SV {context.student_id}</span>
          </div>

          <div className="inline-flex items-center gap-1 px-2 py-1 bg-slate-100 rounded-md text-slate-600 font-medium">
            <span>{context.module_code} · {context.presentation_code}</span>
          </div>

          <div
            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md font-bold text-[11px] ${
              isHighRisk
                ? "bg-rose-50 text-rose-700 border border-rose-200"
                : "bg-emerald-50 text-emerald-700 border border-emerald-200"
            }`}
          >
            <span>Rủi ro: {riskPercentage}%</span>
            <span>({isHighRisk ? "Cao" : "Thấp"})</span>
          </div>

          <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-slate-200/70 text-slate-600 text-[11px]">
            <span>⏱️ Cutoff: Ngày {context.cutoff_day}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:text-emerald-950 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 rounded-md transition"
        >
          <span>🔄 Đổi ngữ cảnh</span>
        </button>
      </div>

      {/* Change Context Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md bg-white rounded-xl shadow-xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Thay đổi Ngữ cảnh Tra cứu AI
              </h3>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 text-lg leading-none"
              >
                ×
              </button>
            </div>

            <form onSubmit={handleSave} className="p-5 space-y-4 text-xs">
              <div>
                <label htmlFor="context-student-id" className="block font-semibold text-slate-700 mb-1">
                  Mã Sinh viên (Student ID)
                </label>
                <input
                  id="context-student-id"
                  type="text"
                  value={editStudentId}
                  onChange={(e) => setEditStudentId(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500 font-mono"
                  placeholder="2065691"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="context-module-code" className="block font-semibold text-slate-700 mb-1">
                    Học phần (Module)
                  </label>
                  <input
                    id="context-module-code"
                    type="text"
                    value={editModule}
                    onChange={(e) => setEditModule(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500"
                    placeholder="AAA"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="context-presentation-code" className="block font-semibold text-slate-700 mb-1">
                    Kỳ học (Presentation)
                  </label>
                  <input
                    id="context-presentation-code"
                    type="text"
                    value={editPresentation}
                    onChange={(e) => setEditPresentation(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500"
                    placeholder="2013J"
                    required
                  />
                </div>
              </div>

              <div>
                <label htmlFor="context-risk-score" className="block font-semibold text-slate-700 mb-1">
                  Điểm Rủi ro Mô phỏng (0.0 - 1.0)
                </label>
                <input
                  id="context-risk-score"
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  value={editRiskScore}
                  onChange={(e) => setEditRiskScore(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500 font-mono"
                  placeholder="0.932"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-3 py-1.5 text-slate-600 hover:bg-slate-100 rounded-md"
                >
                  Đóng
                </button>
                <button
                  type="submit"
                  onClick={handleSave}
                  className="px-4 py-1.5 bg-emerald-700 text-white rounded-md hover:bg-emerald-800 font-semibold cursor-pointer"
                >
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
