"use client";

import React, { useState } from "react";
import { AssistantMessage, FeedbackRating } from "@/types/assistant";
import { CitationPill, renderContentWithCitations } from "./CitationPill";

export interface ChatMessageItemProps {
  message: AssistantMessage;
  isStreaming?: boolean;
  onSelectCitation?: (evidenceId: string) => void;
  onSendFeedback?: (messageId: string, rating: FeedbackRating, comment?: string) => void;
}

export const ChatMessageItem: React.FC<ChatMessageItemProps> = ({
  message,
  isStreaming = false,
  onSelectCitation,
  onSendFeedback,
}) => {
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackRating | null>(null);
  const [showFeedbackModal, setShowFeedbackModal] = useState(false);
  const [feedbackComment, setFeedbackComment] = useState("");

  const isUser = message.sender === "user";

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleThumbsUp = () => {
    setFeedback("THUMBS_UP");
    onSendFeedback?.(message.id, "THUMBS_UP");
  };

  const handleThumbsDown = () => {
    setShowFeedbackModal(true);
  };

  const submitDislike = () => {
    setFeedback("THUMBS_DOWN");
    setShowFeedbackModal(false);
    onSendFeedback?.(message.id, "THUMBS_DOWN", feedbackComment);
  };

  // Helper to render simple markdown: bold, list items, and citations
  const renderFormattedLine = (line: string, lineIndex: number) => {
    // Loại bỏ ký tự escape markdown như \* hoặc \>
    const raw = line
      .replace(/\\\*/g, "*")
      .replace(/\\>/g, ">")
      .trim();

    // Loại bỏ các dòng cảnh báo kỹ thuật cũ nếu có
    if (
      raw.includes("Hệ thống đang hoạt động ở chế độ Dự phòng") ||
      raw.startsWith("> ⚠️")
    ) {
      return null;
    }

    const isBullet = raw.startsWith("- ") || raw.startsWith("• ");
    const isNumbered = /^\d+\.\s/.test(raw);

    const cleanLine = isBullet
      ? raw.replace(/^[-•]\s*/, "")
      : isNumbered
      ? raw.replace(/^\d+\.\s*/, "")
      : raw;

    // Split bold text **bold**
    const parts = cleanLine.split(/(\*\*[^*]+\*\*)/g);
    const content = parts.map((part, pIdx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        const text = part.slice(2, -2);
        return (
          <strong key={`bold-${pIdx}`} style={{ fontWeight: 700, color: "var(--ink)" }}>
            {renderContentWithCitations(text, onSelectCitation)}
          </strong>
        );
      }
      return renderContentWithCitations(part, onSelectCitation);
    });

    if (isBullet) {
      return (
        <li key={`line-${lineIndex}`} style={{ margin: "4px 0" }}>
          {content}
        </li>
      );
    }

    if (isNumbered) {
      return (
        <li key={`line-${lineIndex}`} style={{ margin: "4px 0" }}>
          {content}
        </li>
      );
    }

    if (!raw) {
      return <div key={`empty-${lineIndex}`} style={{ height: "8px" }} />;
    }

    return (
      <p key={`line-${lineIndex}`} style={{ margin: "8px 0", lineHeight: 1.6 }}>
        {content}
      </p>
    );
  };

  if (isUser) {
    return (
      <div className="assistant-msg-row user-row">
        <div className="user-bubble">
          <div className="bubble-sender">👤 Cố vấn học tập</div>
          <div>{message.content}</div>
        </div>
      </div>
    );
  }

  // Determine badge for Assistant
  const method = message.generation_method || "llm";
  let badgeLabel = "⚡ LLM Sinh";
  let badgeClass = "llm";
  if (method === "rule_template") {
    badgeLabel = "🛡️ Chế độ dự phòng";
    badgeClass = "fallback";
  } else if (method === "mock") {
    badgeLabel = "🧪 Mô phỏng";
    badgeClass = "mock";
  }

  const lines = message.content.split("\n");

  const inlineCitations = new Set(
    Array.from(message.content.matchAll(/\[evidence:([^\]]+)\]/g)).map((m) => m[1])
  );
  const trayCitations = (message.citations || []).filter((eid) => !inlineCitations.has(eid));

  return (
    <div className="assistant-msg-row ai-row">
      <div className="ai-card">
        {/* Card Header */}
        <div className="ai-card-head">
          <div className="ai-brand">
            <span className="spark">✦</span>
            <span>LearnGuard Copilot</span>
          </div>

          <div className="ai-meta">
            <span className={`gen-badge ${badgeClass}`}>{badgeLabel}</span>
            {message.latency_ms !== undefined && (
              <span>{message.latency_ms}ms</span>
            )}
          </div>
        </div>

        {/* Card Content Body */}
        <div className="ai-body">
          {lines.map((line, idx) => renderFormattedLine(line, idx))}
          {isStreaming && (
            <span
              className="cursor-pulse"
              data-testid="blinking-cursor"
              aria-label="Đang tạo phản hồi"
            />
          )}

          {/* Citations Tray */}
          {trayCitations.length > 0 && (
            <div
              className="citations-tray"
              style={{
                marginTop: "12px",
                paddingTop: "8px",
                borderTop: "1px dashed var(--border, #e2e8f0)",
                display: "flex",
                alignItems: "center",
                gap: "8px",
                flexWrap: "wrap",
              }}
            >
              <span style={{ fontSize: "12px", color: "var(--muted, #64748b)", fontWeight: 500 }}>
                Bằng chứng:
              </span>
              {trayCitations.map((eid, idx) => (
                <CitationPill
                  key={`tray-${eid}-${idx}`}
                  evidenceId={eid}
                  onClick={onSelectCitation}
                />
              ))}
            </div>
          )}
        </div>

        {/* Action Controls */}
        <div className="ai-card-actions">
          <button
            type="button"
            onClick={handleCopy}
            className="action-btn"
            aria-label="Sao chép câu trả lời"
          >
            📋 {copied ? "Đã chép" : "Sao chép"}
          </button>

          <button
            type="button"
            onClick={handleThumbsUp}
            className={`action-btn ${feedback === "THUMBS_UP" ? "active" : ""}`}
            aria-label="Đánh giá hữu ích"
          >
            👍 Hữu ích
          </button>

          <button
            type="button"
            onClick={handleThumbsDown}
            className={`action-btn ${feedback === "THUMBS_DOWN" ? "active" : ""}`}
            aria-label="Báo cáo câu trả lời chưa chuẩn"
          >
            👎 Cần cải thiện
          </button>
        </div>

        {/* Thumbs Down Feedback Modal */}
        {showFeedbackModal && (
          <div className="modal-overlay">
            <div className="context-modal-box">
              <h3 style={{ margin: "0 0 10px", fontSize: "14px" }}>
                Bạn nhận thấy câu trả lời này có vấn đề gì?
              </h3>
              <p style={{ fontSize: "12px", color: "var(--muted)", margin: "0 0 12px" }}>
                Phản hồi của cố vấn giúp cải thiện chất lượng mô hình và bảo đảm an toàn dữ liệu.
              </p>

              <textarea
                className="field-input"
                rows={3}
                value={feedbackComment}
                onChange={(e) => setFeedbackComment(e.target.value)}
                placeholder="Ví dụ: Thiếu trích dẫn bằng chứng, giải thích chưa sát thực tế..."
              />

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "12px" }}>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setShowFeedbackModal(false)}
                >
                  Hủy
                </button>
                <button
                  type="button"
                  className="primary"
                  onClick={submitDislike}
                >
                  Gửi phản hồi
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
