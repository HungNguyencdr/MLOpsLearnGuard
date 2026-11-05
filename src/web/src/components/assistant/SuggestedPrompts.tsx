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
          id: "factors-contribution",
          label: "Các yếu tố nào đóng góp vào dự báo rủi ro?",
          icon: "📈",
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
    <div className="suggested-prompts-bar">
      <div className="prompts-label">Gợi ý câu hỏi nhanh:</div>
      <div className="prompts-wrap">
        {prompts.map((p) => (
          <button
            key={p.id}
            type="button"
            disabled={disabled}
            onClick={() => onSelectPrompt(p.label)}
            className="prompt-chip"
          >
            <span aria-hidden="true">{p.icon}</span>
            <span>{p.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
