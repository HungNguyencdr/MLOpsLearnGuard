"use client";

import React from "react";

export interface SuggestedPromptsProps {
  onSelectPrompt: (prompt: string) => void;
  riskScore?: number;
  disabled?: boolean;
}

export const SuggestedPrompts: React.FC<SuggestedPromptsProps> = ({
  onSelectPrompt,
  riskScore,
  disabled = false,
}) => {
  const isHighRisk = (riskScore ?? 0.5) >= 0.4004;

  const prompts = isHighRisk
    ? [
        {
          id: "why-high-risk",
          label: "Tại sao sinh viên có rủi ro cao?",
          icon: "🔍",
        },
        {
          id: "compare-cohort",
          label: "So sánh tương tác VLE với trung bình lớp?",
          icon: "📊",
        },
        {
          id: "intervention-advice",
          label: "Đề xuất phương án can thiệp theo quy chế?",
          icon: "💡",
        },
        {
          id: "cutoff-history",
          label: "Tóm tắt dữ liệu nộp bài trước ngày 27?",
          icon: "⏱️",
        },
      ]
    : [
        {
          id: "status-check",
          label: "Tóm tắt tiến độ học tập của sinh viên?",
          icon: "📈",
        },
        {
          id: "compare-cohort",
          label: "So sánh với điểm trung bình khóa?",
          icon: "📊",
        },
        {
          id: "support-options",
          label: "Các kênh hỗ trợ học tập khuyến nghị?",
          icon: "💡",
        },
      ];

  return (
    <div className="flex flex-col gap-1.5 py-2">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider">
        <span>Gợi ý câu hỏi nhanh:</span>
      </div>
      <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none flex-wrap">
        {prompts.map((p) => (
          <button
            key={p.id}
            type="button"
            disabled={disabled}
            onClick={() => onSelectPrompt(p.label)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-full shadow-xs hover:border-emerald-500 hover:text-emerald-700 hover:bg-emerald-50/50 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 active:scale-98 transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <span>{p.icon}</span>
            <span>{p.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
