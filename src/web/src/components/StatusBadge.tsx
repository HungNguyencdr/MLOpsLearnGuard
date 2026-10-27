import React, { type ReactNode } from "react";

export type BadgeTone = "danger" | "warning" | "success" | "info" | "neutral";

export interface StatusBadgeProps {
  status?: string;
  tone?: BadgeTone;
  children?: ReactNode;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  tone,
  children,
  className = "",
}) => {
  // Auto-resolve tone from status if tone is not explicitly given
  let resolvedTone: BadgeTone = tone || "neutral";

  if (!tone && status) {
    const s = status.toLowerCase();
    if (s.includes("danger") || s.includes("fail") || s === "high" || s === "intervene" || s === "reject") {
      resolvedTone = "danger";
    } else if (s.includes("warn") || s === "medium" || s === "monitor" || s === "edit") {
      resolvedTone = "warning";
    } else if (s === "ready" || s === "success" || s === "approve" || s === "brief_validated") {
      resolvedTone = "success";
    } else if (s.includes("info") || s === "brief_fallback") {
      resolvedTone = "info";
    } else {
      resolvedTone = "neutral";
    }
  }

  const content = children || status;

  return (
    <span className={`badge badge-${resolvedTone} ${className}`}>
      <span className="badge-dot" />
      {content}
    </span>
  );
};
