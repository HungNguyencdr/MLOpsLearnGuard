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
      <div className="assistant-empty-box">
        <div className="orb">✦</div>
        <h3>LearnGuard AI Copilot sẵn sàng hỗ trợ</h3>
        <p>
          {studentId
            ? `Tôi có thể giải thích các yếu tố đóng góp vào dự báo rủi ro, đối chiếu dữ liệu OULAD ngày 0–27 và gợi ý phương án can thiệp học tập cho sinh viên ${studentId}.`
            : "Đặt câu hỏi hoặc chọn các câu hỏi gợi ý bên dưới để giải thích các yếu tố đóng góp vào dự báo rủi ro học tập của sinh viên."}
        </p>

        <div className="guardrails-list">
          <span className="guardrail-tag">🛡️ Bằng chứng thực tế OULAD</span>
          <span className="guardrail-tag">⏱️ Cố định mốc Cutoff Ngày 27</span>
          <span className="guardrail-tag">👤 Cố vấn là người ra quyết định</span>
        </div>
      </div>
    );
  }

  return (
    <div className="assistant-messages-area">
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
