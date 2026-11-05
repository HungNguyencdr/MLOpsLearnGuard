"use client";

import React, { useState } from "react";
import { AssistantMessage, FeedbackRating } from "@/types/assistant";
import { renderContentWithCitations } from "./CitationPill";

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
      // Fallback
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
    // Check if bullet point
    const isBullet = line.trim().startsWith("- ") || line.trim().startsWith("• ");
    const isNumbered = /^\d+\.\s/.test(line.trim());

    // Split bold text **bold**
    const parts = line.split(/(\*\*[^*]+\*\*)/g);
    const content = parts.map((part, pIdx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        const text = part.slice(2, -2);
        return (
          <strong key={`bold-${pIdx}`} className="font-bold text-slate-900">
            {renderContentWithCitations(text, onSelectCitation)}
          </strong>
        );
      }
      return renderContentWithCitations(part, onSelectCitation);
    });

    if (isBullet) {
      return (
        <li key={`line-${lineIndex}`} className="ml-4 list-disc pl-1 my-1">
          {content}
        </li>
      );
    }

    if (isNumbered) {
      return (
        <li key={`line-${lineIndex}`} className="ml-4 list-decimal pl-1 my-1">
          {content}
        </li>
      );
    }

    return (
      <p key={`line-${lineIndex}`} className="my-1.5 leading-relaxed">
        {content}
      </p>
    );
  };

  if (isUser) {
    return (
      <div className="flex justify-end gap-3 my-4">
        <div className="max-w-[85%] sm:max-w-[75%] rounded-2xl rounded-tr-sm bg-emerald-700 text-white px-4 py-3 shadow-xs">
          <div className="flex items-center gap-2 mb-1 text-[11px] font-medium text-emerald-200">
            <span>👤 Cố vấn học tập</span>
          </div>
          <div className="text-sm whitespace-pre-wrap leading-relaxed">
            {message.content}
          </div>
        </div>
      </div>
    );
  }

  // Assistant Message
  const lines = message.content ? message.content.split("\n") : [];
  const citationCount = message.citations?.length || 0;

  return (
    <div className="flex flex-col gap-2 my-4">
      <div className="flex items-start gap-3">
        {/* AI Avatar */}
        <div className="w-8 h-8 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center font-bold text-sm shrink-0 border border-emerald-200 shadow-2xs mt-1">
          ✦
        </div>

        <div className="flex-1 min-w-0 bg-white border border-slate-200/90 rounded-2xl rounded-tl-sm p-4 shadow-xs">
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2 mb-2 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-800">LearnGuard Copilot</span>
              {message.generation_method === "rule_template" ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold bg-amber-50 text-amber-800 border border-amber-200 rounded-md">
                  🛡️ Quy tắc An toàn
                </span>
              ) : message.generation_method === "mock" ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold bg-sky-50 text-sky-800 border border-sky-200 rounded-md">
                  🧪 Mock Thử nghiệm
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-md">
                  ⚡ LLM Sinh
                </span>
              )}
            </div>

            {message.latency_ms && (
              <span className="text-[11px] text-slate-400 font-mono">
                {message.latency_ms}ms
              </span>
            )}
          </div>

          {/* Body Content */}
          <div className="text-sm text-slate-700">
            {lines.length > 0 ? (
              lines.map((line, idx) => renderFormattedLine(line, idx))
            ) : isStreaming ? (
              <span className="text-slate-400 italic">Đang suy nghĩ câu trả lời...</span>
            ) : null}

            {isStreaming && (
              <span
                data-testid="blinking-cursor"
                className="inline-block w-2 h-4 ml-1 bg-emerald-600 animate-pulse align-middle"
              />
            )}
          </div>

          {/* Footer Controls & Citations */}
          {!isStreaming && message.content && (
            <div className="flex flex-wrap items-center justify-between gap-2 mt-3 pt-2.5 border-t border-slate-100 text-xs">
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={handleCopy}
                  aria-label="Sao chép nội dung"
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-md transition"
                >
                  <span>{copied ? "✓ Đã chép" : "📋 Sao chép"}</span>
                </button>

                <button
                  type="button"
                  onClick={handleThumbsUp}
                  aria-label="Đánh giá hữu ích"
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md transition ${
                    feedback === "THUMBS_UP"
                      ? "text-emerald-700 bg-emerald-50 font-bold"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  <span>👍 Hữu ích</span>
                </button>

                <button
                  type="button"
                  onClick={handleThumbsDown}
                  aria-label="Báo cáo câu trả lời chưa chuẩn"
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md transition ${
                    feedback === "THUMBS_DOWN"
                      ? "text-rose-700 bg-rose-50 font-bold"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  <span>👎 Cần cải thiện</span>
                </button>
              </div>

              {citationCount > 0 && (
                <div className="flex items-center gap-1 text-[11px] text-emerald-800 font-medium bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                  <span>⚡ {citationCount} Bằng chứng kiểm chứng</span>
                </div>
              )}
            </div>
          )}

          {/* Thumbs Down Reason Modal */}
          {showFeedbackModal && (
            <div className="mt-3 p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs">
              <p className="font-semibold text-slate-800 mb-2">
                Bạn nhận thấy câu trả lời này có vấn đề gì?
              </p>
              <textarea
                value={feedbackComment}
                onChange={(e) => setFeedbackComment(e.target.value)}
                placeholder="Ví dụ: Bằng chứng chưa chính xác, suy diễn ngoài dữ liệu..."
                className="w-full p-2 border border-slate-300 rounded-md text-xs bg-white focus:outline-none focus:ring-1 focus:ring-emerald-500 mb-2"
                rows={2}
              />
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowFeedbackModal(false)}
                  className="px-2.5 py-1 text-slate-600 hover:bg-slate-200 rounded"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  onClick={submitDislike}
                  className="px-3 py-1 bg-slate-800 text-white rounded hover:bg-slate-900 font-medium"
                >
                  Gửi phản hồi
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
