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
    <aside
      className={`w-72 sm:w-80 border-r border-slate-200 bg-white flex flex-col h-full shrink-0 ${className}`}
    >
      {/* Header */}
      <div className="p-3.5 border-b border-slate-100 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md bg-emerald-600 text-white flex items-center justify-center font-bold text-xs">
            ✦
          </div>
          <h2 className="text-sm font-bold text-slate-800">Hội thoại AI</h2>
        </div>

        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1 text-slate-400 hover:text-slate-600 rounded"
            aria-label="Đóng thanh lịch sử"
          >
            ✕
          </button>
        )}
      </div>

      {/* New Chat Button & Search */}
      <div className="p-3 border-b border-slate-100 space-y-2">
        <button
          type="button"
          onClick={onCreateThread}
          className="w-full flex items-center justify-center gap-2 py-2 px-3 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-xs font-semibold shadow-xs transition active:scale-98 cursor-pointer"
        >
          <span className="text-base font-bold leading-none">+</span>
          <span>Cuộc trò chuyện mới</span>
        </button>

        <div className="relative">
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Tìm theo mã SV, tiêu đề..."
            aria-label="Tìm kiếm cuộc trò chuyện"
            className="w-full pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-1 focus:ring-emerald-500 focus:bg-white transition"
          />
          <svg
            aria-hidden="true"
            className="absolute left-2.5 top-2.5 text-slate-400 pointer-events-none"
            width={12}
            height={12}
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
        </div>
      </div>

      {/* Thread List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {filteredThreads.length === 0 ? (
          <div className="p-4 text-center text-xs text-slate-400">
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
                className={`w-full text-left p-2.5 rounded-lg text-xs transition cursor-pointer flex flex-col gap-1 ${
                  isActive
                    ? "bg-emerald-50 border border-emerald-200 text-emerald-950 font-medium shadow-2xs"
                    : "hover:bg-slate-50 border border-transparent text-slate-700"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-semibold truncate">{thread.title}</span>
                  {thread.student_id && (
                    <span className="shrink-0 px-1.5 py-0.5 text-[10px] bg-slate-100 rounded text-slate-600 font-mono">
                      {thread.student_id}
                    </span>
                  )}
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>{thread.message_count} tin nhắn</span>
                  <span>{thread.updated_at}</span>
                </div>
              </button>
            );
          })
        )}
      </div>

      {/* Sidebar Footer */}
      <div className="p-3 border-t border-slate-100 text-[11px] text-slate-400 text-center">
        LearnGuard Decision-Support · Day 27 Cutoff
      </div>
    </aside>
  );
};
