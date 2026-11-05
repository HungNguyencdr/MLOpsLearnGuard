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
}) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  if (messages.length === 0) {
    return (
      <div className="assistant-empty-box">
        <div className="orb">✦</div>
        <h3>LearnGuard AI Copilot</h3>
        <p>
          Nhập câu hỏi vào ô bên dưới hoặc chọn câu hỏi gợi ý để bắt đầu.
        </p>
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
