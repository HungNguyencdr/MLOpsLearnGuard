"use client";

import React from "react";

export interface CitationPillProps {
  evidenceId: string;
  label?: string;
  onClick?: (evidenceId: string) => void;
  className?: string;
}

export const CitationPill: React.FC<CitationPillProps> = ({
  evidenceId,
  label,
  onClick,
  className = "",
}) => {
  const handleClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    onClick?.(evidenceId);
  };

  const displayLabel = label || "Xem bằng chứng";

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label={`Xem chi tiết bằng chứng ${evidenceId}`}
      title={`Bằng chứng: ${evidenceId} (Nhấp để mở chi tiết OULAD & SHAP)`}
      className={`citation-pill ${className}`}
      data-evidence-id={evidenceId}
    >
      <span aria-hidden="true" className="bolt">⚡</span>
      <span>{displayLabel}</span>
    </button>
  );
};

export const CITATION_REGEX = /\[evidence:([a-zA-Z0-9\-_]+)\]/g;

/**
 * Parses a string and replaces `[evidence:ev-xxx]` tags with interactive `CitationPill` components.
 */
export function renderContentWithCitations(
  content: string,
  onSelectCitation?: (evidenceId: string) => void
): React.ReactNode[] {
  if (!content) return [];

  const elements: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  CITATION_REGEX.lastIndex = 0;

  while ((match = CITATION_REGEX.exec(content)) !== null) {
    const textBefore = content.substring(lastIndex, match.index);
    if (textBefore) {
      elements.push(textBefore);
    }

    const evidenceId = match[1];
    elements.push(
      <CitationPill
        key={`citation-${match.index}-${evidenceId}`}
        evidenceId={evidenceId}
        onClick={onSelectCitation}
      />
    );

    lastIndex = match.index + match[0].length;
  }

  const remainingText = content.substring(lastIndex);
  if (remainingText) {
    elements.push(remainingText);
  }

  return elements;
}
