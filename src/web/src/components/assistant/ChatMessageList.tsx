"use client";

import React, { useEffect, useRef } from "react";
import { AssistantMessage, FeedbackRating } from "@/types/assistant";
import { ChatMessageItem } from "./ChatMessageItem";

export interface ChatMessageListProps {
  messages: AssistantMessage[];
  isStreaming?: boolean;
  onSelectCitation?: (evidenceId: string) => void;
  onSendFeedback?: (messageId: string, rating: FeedbackRating, comment?: string) => void;
  studentId?: string;
}

export const ChatMessageList: React.FC<ChatMessageListProps> = ({
  messages,
  isStreaming = false,
  onSelectCitation,
  onSendFeedback,
  studentId,
}) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center text-center p-8 text-slate-500">
        <div className="w-14 h-14 rounded-2xl bg-emerald-100 text-emerald-800 flex items-center justify-center text-2xl font-bold mb-4 shadow-sm">
          ✦
        </div>
        <h3 className="text-lg font-bold text-slate-800 mb-2">
          LearnGuard AI Copilot sẵn sàng hỗ trợ
        </h3>
        <p className="max-w-md text-sm text-slate-500 mb-6 leading-relaxed">
          {studentId
            ? `Tôi có thể giải thích nguyên nhân rủi ro, đối chiếu dữ liệu OULAD ngày 0–27 và đề xuất can thiệp cho sinh viên ${studentId}.`
            : "Đặt câu hỏi hoặc chọn các câu hỏi gợi ý bên dưới để phân tích rủi ro học tập của sinh viên."}
        </p>

        <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-slate-500">
          <span className="px-2.5 py-1 bg-slate-100 rounded-full font-medium">
            🛡️ Bằng chứng thực tế OULAD
          </span>
          <span className="px-2.5 py-1 bg-slate-100 rounded-full font-medium">
            ⏱️ Cố định mốc Cutoff Ngày 27
          </span>
          <span className="px-2.5 py-1 bg-slate-100 rounded-full font-medium">
            👤 Cố vấn là người ra quyết định
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-3 space-y-2">
      {messages.map((msg, index) => {
        const isLast = index === messages.length - 1;
        const isItemStreaming = isStreaming && isLast && msg.sender === "assistant";
        return (
          <ChatMessageItem
            key={msg.id}
            message={msg}
            isStreaming={isItemStreaming}
            onSelectCitation={onSelectCitation}
            onSendFeedback={onSendFeedback}
          />
        );
      })}
      <div ref={bottomRef} />
    </div>
  );
};
