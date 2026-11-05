"use client";

import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/common/Icon";

interface Message {
  id: string;
  sender: "advisor" | "student";
  text: string;
  timestamp: string;
}

export interface StudentChatProps {
  studentId: string;
  studentName?: string;
  onRecordIntervention?: (channel: "chat" | "email", summary: string) => Promise<void>;
  busy?: boolean;
  isFloating?: boolean;
  onClose?: () => void;
}

export function StudentChat({
  studentId,
  studentName,
  busy = false,
  isFloating = false,
  onClose,
}: StudentChatProps) {
  const [activeTab, setActiveTab] = useState<"chat" | "email">("chat");
  const [inputText, setInputText] = useState("");
  const [emailSubject, setEmailSubject] = useState(`[LearnGuard] Trao đổi về tiến độ học tập - SV ${studentId}`);
  const [emailBody, setEmailBody] = useState(
    `Chào em,\n\nThầy/cô liên hệ để trao đổi về tình hình học tập và hỗ trợ em trong học phần này. Em vui lòng kiểm tra và phản hồi sớm giúp thầy/cô nhé.\n\nTrân trọng,\nCố vấn học tập.`
  );
  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Load chat history from localStorage for this student
  useEffect(() => {
    const storageKey = `learnguard_chat_${studentId}`;
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) {
        setMessages(JSON.parse(saved));
      } else {
        const initial: Message[] = [
          {
            id: "msg-1",
            sender: "advisor",
            text: `Chào em, thầy/cô theo dõi tiến độ học phần và muốn hỏi thăm tình hình học tập của em. Em có gặp khó khăn gì không?`,
            timestamp: "09:00",
          },
          {
            id: "msg-2",
            sender: "student",
            text: `Dạ em chào thầy/cô, tuần vừa rồi em bận việc gia đình nên chưa vào LMS làm bài kịp ạ. Em đang cố gắng hoàn thành sớm trong tuần này.`,
            timestamp: "09:15",
          },
        ];
        setMessages(initial);
        localStorage.setItem(storageKey, JSON.stringify(initial));
      }
    } catch {
      // fallback
    }
  }, [studentId]);

  // Scroll to bottom when new messages arrive
  useEffect(() => {
    if (activeTab === "chat") {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, activeTab]);

  const saveMessages = (newMsgs: Message[]) => {
    setMessages(newMsgs);
    try {
      localStorage.setItem(`learnguard_chat_${studentId}`, JSON.stringify(newMsgs));
    } catch {
      // ignore
    }
  };

  const handleSendMessage = () => {
    if (!inputText.trim()) return;
    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    const newMsg: Message = {
      id: `msg-${Date.now()}`,
      sender: "advisor",
      text: inputText.trim(),
      timestamp: timeStr,
    };
    const updated = [...messages, newMsg];
    saveMessages(updated);
    setInputText("");
  };

  const handleApplyTemplate = (tmpl: string) => {
    setInputText(tmpl);
  };

  const containerStyle: React.CSSProperties = isFloating
    ? {
        position: "fixed",
        bottom: "20px",
        right: "20px",
        width: "390px",
        maxWidth: "calc(100vw - 32px)",
        maxHeight: "560px",
        background: "#ffffff",
        borderRadius: "14px",
        border: "1px solid var(--border-subtle, #cbd5e1)",
        boxShadow: "0 12px 32px rgba(15, 23, 42, 0.2), 0 2px 8px rgba(0, 0, 0, 0.08)",
        zIndex: 1050,
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        padding: "14px",
      }
    : {
        background: "#ffffff",
        borderRadius: "14px",
        border: "1px solid var(--border-subtle, #e2e8f0)",
        padding: "14px",
        boxShadow: "var(--shadow, 0 8px 30px rgba(20, 41, 34, 0.06))",
        display: "flex",
        flexDirection: "column",
        height: "100%",
        width: "100%",
        minHeight: "440px",
        overflow: "hidden",
        boxSizing: "border-box",
      };

  return (
    <div className="student-chat-widget" style={containerStyle}>
      {/* 1. Fixed Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px", flexShrink: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: 0 }}>
          <div
            style={{
              width: "34px",
              height: "34px",
              borderRadius: "50%",
              background: "var(--accent, #2563eb)",
              color: "#ffffff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontWeight: 700,
              fontSize: "12px",
              flexShrink: 0,
            }}
          >
            SV
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontWeight: 700, fontSize: "13px", color: "var(--ink, #0f172a)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              Trao đổi với sinh viên
            </div>
            <div style={{ fontSize: "11px", color: "var(--muted, #64748b)" }}>
              Mã SV: {studentName || studentId}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "6px", flexShrink: 0 }}>
          {/* Tab switch */}
          <div style={{ display: "flex", background: "var(--surface-sunken, #f1f5f9)", borderRadius: "6px", padding: "2px" }}>
            <button
              type="button"
              onClick={() => setActiveTab("chat")}
              style={{
                padding: "3px 8px",
                fontSize: "11px",
                fontWeight: 600,
                border: "none",
                borderRadius: "5px",
                cursor: "pointer",
                background: activeTab === "chat" ? "#ffffff" : "transparent",
                color: activeTab === "chat" ? "var(--ink, #0f172a)" : "var(--muted, #64748b)",
                boxShadow: activeTab === "chat" ? "0 1px 2px rgba(0,0,0,0.06)" : "none",
              }}
            >
              Trò chuyện
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("email")}
              style={{
                padding: "3px 8px",
                fontSize: "11px",
                fontWeight: 600,
                border: "none",
                borderRadius: "5px",
                cursor: "pointer",
                background: activeTab === "email" ? "#ffffff" : "transparent",
                color: activeTab === "email" ? "var(--ink, #0f172a)" : "var(--muted, #64748b)",
                boxShadow: activeTab === "email" ? "0 1px 2px rgba(0,0,0,0.06)" : "none",
              }}
            >
              Gửi Email
            </button>
          </div>

          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Đóng khung chat"
              style={{
                background: "transparent",
                border: "none",
                cursor: "pointer",
                padding: "4px",
                color: "var(--muted, #64748b)",
                borderRadius: "4px",
                display: "flex",
                alignItems: "center",
              }}
            >
              <Icon name="close" size={18} />
            </button>
          )}
        </div>
      </div>

      {/* 2. Conversation Area */}
      {activeTab === "chat" ? (
        <div style={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}>
          {/* Scrollable messages */}
          <div
            style={{
              background: "var(--surface-sunken, #f8fafc)",
              borderRadius: "8px",
              border: "1px solid var(--border-subtle, #e2e8f0)",
              padding: "10px",
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
              display: "flex",
              flexDirection: "column",
              gap: "8px",
              marginBottom: "8px",
            }}
          >
            {messages.map((m) => {
              const isAdvisor = m.sender === "advisor";
              return (
                <div
                  key={m.id}
                  style={{
                    alignSelf: isAdvisor ? "flex-end" : "flex-start",
                    maxWidth: "85%",
                    background: isAdvisor ? "var(--accent, #2563eb)" : "#ffffff",
                    color: isAdvisor ? "#ffffff" : "var(--ink, #0f172a)",
                    padding: "7px 10px",
                    borderRadius: isAdvisor ? "12px 12px 2px 12px" : "12px 12px 12px 2px",
                    fontSize: "12px",
                    lineHeight: 1.4,
                    border: isAdvisor ? "none" : "1px solid #e2e8f0",
                    boxShadow: "0 1px 2px rgba(0,0,0,0.03)",
                    wordBreak: "break-word",
                  }}
                >
                  <div style={{ fontSize: "10px", opacity: 0.8, marginBottom: "2px", fontWeight: 600 }}>
                    {isAdvisor ? "Cố vấn" : `SV ${studentId}`} · {m.timestamp}
                  </div>
                  <div>{m.text}</div>
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>

          {/* 3. Fixed Composer */}
          <div style={{ flexShrink: 0 }}>
            {/* Quick template chips */}
            <div style={{ display: "flex", gap: "4px", flexWrap: "wrap", marginBottom: "6px" }}>
              {[
                "Nhắc nhở nộp bài tập",
                "Hẹn gặp qua Google Meet",
                "Hỏi thăm khó khăn",
              ].map((tmpl) => (
                <button
                  key={tmpl}
                  type="button"
                  onClick={() => handleApplyTemplate(tmpl)}
                  style={{
                    fontSize: "10px",
                    padding: "2px 7px",
                    background: "rgba(59, 130, 246, 0.08)",
                    border: "1px solid rgba(59, 130, 246, 0.2)",
                    borderRadius: "10px",
                    color: "var(--accent, #2563eb)",
                    cursor: "pointer",
                  }}
                >
                  + {tmpl}
                </button>
              ))}
            </div>

            {/* Input & Send */}
            <div style={{ display: "flex", gap: "6px" }}>
              <input
                className="field-input"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage();
                  }
                }}
                placeholder="Nhập tin nhắn… (Enter để gửi)"
                style={{ flex: 1, fontSize: "12px", padding: "6px 10px" }}
              />
              <button
                type="button"
                className="primary"
                onClick={handleSendMessage}
                disabled={!inputText.trim()}
                style={{ padding: "0 14px", fontSize: "12px", fontWeight: 600, flexShrink: 0 }}
              >
                Gửi
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}>
          <div style={{ marginBottom: "6px", flexShrink: 0 }}>
            <label style={{ fontSize: "11px", fontWeight: 600, color: "var(--muted)", display: "block", marginBottom: "2px" }}>
              Tiêu đề Email
            </label>
            <input
              className="field-input"
              value={emailSubject}
              onChange={(e) => setEmailSubject(e.target.value)}
              style={{ width: "100%", fontSize: "12px", padding: "6px 8px" }}
            />
          </div>

          <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", marginBottom: "8px" }}>
            <label style={{ fontSize: "11px", fontWeight: 600, color: "var(--muted)", display: "block", marginBottom: "2px" }}>
              Nội dung Email
            </label>
            <textarea
              className="field-input"
              value={emailBody}
              onChange={(e) => setEmailBody(e.target.value)}
              style={{ width: "100%", flex: 1, minHeight: "100px", fontSize: "12px", resize: "none", padding: "6px 8px" }}
            />
          </div>

          <button
            type="button"
            className="primary full"
            disabled={busy || !emailBody.trim()}
            onClick={() => {
              const prevSubject = emailSubject;
              setEmailSubject(`[LearnGuard] Trao đổi về tiến độ học tập - SV ${studentId}`);
              alert(`Đã gửi email: "${prevSubject}" đến sinh viên.`);
            }}
            style={{
              padding: "8px 12px",
              fontSize: "12px",
              fontWeight: 600,
              borderRadius: "8px",
              flexShrink: 0,
            }}
          >
            Gửi Email tới sinh viên
          </button>
        </div>
      )}
    </div>
  );
}
