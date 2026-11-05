"use client";

import React from "react";

export interface CitationPillProps {
  evidenceId: string;
  onClick?: (evidenceId: string) => void;
  className?: string;
}

export const CitationPill: React.FC<CitationPillProps> = ({
  evidenceId,
  onClick,
  className = "",
}) => {
  const handleClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    onClick?.(evidenceId);
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label={`Xem chi tiết bằng chứng ${evidenceId}`}
      title={`Bằng chứng: ${evidenceId} (Click để mở chi tiết OULAD/SHAP)`}
      className={`inline-flex items-center gap-1 px-2 py-0.5 mx-1 my-0.5 text-xs font-semibold rounded-full border transition-all cursor-pointer select-none bg-emerald-50 text-emerald-800 border-emerald-300 hover:bg-emerald-100 hover:border-emerald-400 active:scale-95 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 ${className}`}
    >
      <span aria-hidden="true" className="text-amber-500 font-bold">⚡</span>
      <span className="font-mono">{evidenceId}</span>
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
