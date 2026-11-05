"use client";

import React, { useState } from "react";
import { AssistantThread } from "@/types/assistant";

export interface AssistantSidebarProps {
  threads: AssistantThread[];
  activeThreadId: string;
  onSelectThread: (threadId: string) => void;
  onCreateThread: () => void;
  onCloseMobile?: () => void;
  className?: string;
}

export const AssistantSidebar: React.FC<AssistantSidebarProps> = ({
  threads,
  activeThreadId,
  onSelectThread,
  onCreateThread,
  onCloseMobile,
  className = "",
}) => {
  const [searchTerm, setSearchTerm] = useState("");

  const filteredThreads = threads.filter((t) => {
    const q = searchTerm.toLowerCase();
    const titleMatch = t.title.toLowerCase().includes(q);
    const studentMatch = t.student_id?.toLowerCase().includes(q);
    return titleMatch || Boolean(studentMatch);
  });

  return (
    <aside className={`assistant-conv-sidebar ${className}`}>
      {/* Header */}
      <div className="sidebar-head">
        <div className="head-title">
          <span className="spark-icon">✦</span>
          <h2>Hội thoại AI</h2>
        </div>

        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="action-btn"
            style={{ padding: "4px 8px" }}
            aria-label="Đóng thanh lịch sử"
          >
            ✕
          </button>
        )}
      </div>

      {/* New Chat Button & Search */}
      <div className="sidebar-actions">
        <button
          type="button"
          onClick={onCreateThread}
          className="new-chat-button"
        >
          <span style={{ fontSize: "16px", fontWeight: "bold" }}>+</span>
          <span>Cuộc trò chuyện mới</span>
        </button>

        <div className="search-box">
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
            <circle cx="11" cy="11" r="8" />
            <path d="m21 21-4.3-4.3" />
          </svg>
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Tìm theo mã SV, tiêu đề..."
            aria-label="Tìm kiếm cuộc trò chuyện"
          />
        </div>
      </div>

      {/* Thread List */}
      <div className="thread-list">
        {filteredThreads.length === 0 ? (
          <div style={{ padding: "20px 10px", textAlign: "center", fontSize: "11px", color: "var(--muted)" }}>
            Không tìm thấy cuộc trò chuyện nào
          </div>
        ) : (
          filteredThreads.map((thread) => {
            const isActive = thread.id === activeThreadId;
            return (
              <button
                key={thread.id}
                type="button"
                onClick={() => {
                  onSelectThread(thread.id);
                  onCloseMobile?.();
                }}
                className={`thread-item ${isActive ? "active" : ""}`}
              >
                <div className="item-top">
                  <span className="item-title">{thread.title}</span>
                  {thread.student_id && (
                    <span className="item-student">{thread.student_id}</span>
                  )}
                </div>
                <div className="item-meta">
                  <span>{thread.message_count} tin nhắn</span>
                  <span>{thread.updated_at}</span>
                </div>
              </button>
            );
          })
        )}
      </div>

      {/* Sidebar Footer */}
      <div className="sidebar-foot">
        LearnGuard Decision-Support · Cutoff Ngày 27
      </div>
    </aside>
  );
};
