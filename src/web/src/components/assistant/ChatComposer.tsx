"use client";

import React, { useState, useRef, useEffect } from "react";

export interface ChatComposerProps {
  onSendMessage: (text: string) => void;
  onStopGeneration?: () => void;
  isStreaming?: boolean;
  disabled?: boolean;
  placeholder?: string;
}

export const ChatComposer: React.FC<ChatComposerProps> = ({
  onSendMessage,
  onStopGeneration,
  isStreaming = false,
  disabled = false,
  placeholder = "Nhập câu hỏi dành cho Trợ lý AI (ví dụ: Các yếu tố nào đóng góp vào dự báo rủi ro?)...",
}) => {
  const [text, setText] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea as content expands
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        160
      )}px`;
    }
  }, [text]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleSubmit = () => {
    if (!text.trim() || isStreaming || disabled) return;
    onSendMessage(text);
    setText("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  return (
    <div className="composer-input-box">
      <textarea
        ref={textareaRef}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder={placeholder}
        rows={1}
        aria-label="Nhập câu hỏi trợ lý AI"
      />

      <div className="box-bottom">
        <span>
          Nhấn <b>Enter</b> để gửi, <b>Shift + Enter</b> xuống dòng
        </span>

        <div>
          {isStreaming ? (
            <button
              type="button"
              onClick={onStopGeneration}
              aria-label="Dừng sinh câu trả lời"
              className="stop-button"
            >
              <span className="pulse-dot" style={{ width: "8px", height: "8px", background: "var(--red)", borderRadius: "50%" }} />
              <span>Dừng sinh</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleSubmit}
              disabled={!text.trim() || disabled}
              aria-label="Gửi câu hỏi"
              className="send-button"
            >
              <span>Gửi</span>
              <svg
                aria-hidden="true"
                width={13}
                height={13}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="m22 2-7 20-4-9-9-4Z" />
                <path d="M22 2 11 13" />
              </svg>
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
