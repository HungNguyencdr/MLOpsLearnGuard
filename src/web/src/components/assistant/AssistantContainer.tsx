"use client";

import React, { useState } from "react";
import { AssistantThread, AssistantContext } from "@/types/assistant";
import { useAssistantChat } from "@/hooks/useAssistantChat";
import { AssistantSidebar } from "./AssistantSidebar";
import { ContextBanner } from "./ContextBanner";
import { ChatMessageList } from "./ChatMessageList";
import { SuggestedPrompts } from "./SuggestedPrompts";
import { ChatComposer } from "./ChatComposer";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { RiskFactor } from "@/lib/types";

const INITIAL_THREADS: AssistantThread[] = [
  {
    id: "thread-2065691",
    title: "SV 2065691 · Phân tích rủi ro 93.2%",
    student_id: "2065691",
    module_code: "AAA",
    presentation_code: "2013J",
    updated_at: "Vừa xong",
    message_count: 2,
  },
  {
    id: "thread-100001",
    title: "SV 100001 · Rủi ro thấp 25%",
    student_id: "100001",
    module_code: "AAA",
    presentation_code: "2013J",
    updated_at: "Hôm qua",
    message_count: 3,
  },
  {
    id: "thread-cohort-summary",
    title: "Báo cáo chung Cohort AAA 2013J",
    module_code: "AAA",
    presentation_code: "2013J",
    updated_at: "3 ngày trước",
    message_count: 5,
  },
];

const DEFAULT_CONTEXT: AssistantContext = {
  student_id: "2065691",
  module_code: "AAA",
  presentation_code: "2013J",
  cutoff_day: 27,
  risk_score: 0.932,
  threshold: 0.4004,
};

const DEFAULT_RISK_FACTORS: RiskFactor[] = [
  {
    evidence_id: "ev-vle-homepage-01",
    feature: "vle_homepage_clicks",
    observed_value: 4,
    shap_value: 0.312,
  },
  {
    evidence_id: "ev-assess-avg-02",
    feature: "assess_avg_score",
    observed_value: 42.5,
    shap_value: 0.285,
  },
  {
    evidence_id: "ev-vle-forum-03",
    feature: "vle_forumng_clicks",
    observed_value: 2,
    shap_value: 0.154,
  },
];

export const AssistantContainer: React.FC = () => {
  const [threads, setThreads] = useState<AssistantThread[]>(INITIAL_THREADS);
  const [activeThreadId, setActiveThreadId] = useState<string>("thread-2065691");
  const [context, setContext] = useState<AssistantContext>(DEFAULT_CONTEXT);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  // Evidence Drawer state
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | undefined>();

  const {
    messages,
    isStreaming,
    error,
    sendMessage,
    stopGeneration,
    sendFeedback,
    clearMessages,
  } = useAssistantChat(activeThreadId, context);

  const handleSelectThread = (threadId: string) => {
    setActiveThreadId(threadId);
    const target = threads.find((t) => t.id === threadId);
    if (target && target.student_id) {
      setContext((prev) => ({
        ...prev,
        student_id: target.student_id || prev.student_id,
        module_code: target.module_code || prev.module_code,
        presentation_code: target.presentation_code || prev.presentation_code,
      }));
    }
  };

  const handleCreateThread = () => {
    const newId = `thread-${Date.now()}`;
    const newThread: AssistantThread = {
      id: newId,
      title: `Tra cứu SV ${context.student_id} · ${context.module_code}`,
      student_id: context.student_id,
      module_code: context.module_code,
      presentation_code: context.presentation_code,
      updated_at: "Vừa xong",
      message_count: 0,
    };
    setThreads((prev) => [newThread, ...prev]);
    setActiveThreadId(newId);
    clearMessages();
  };

  const handleSelectCitation = (evidenceId: string) => {
    setSelectedEvidenceId(evidenceId);
    setIsDrawerOpen(true);
  };

  return (
    <div className="flex h-[calc(100vh-80px)] w-full overflow-hidden bg-white border border-slate-200 rounded-xl shadow-xs">
      {/* Desktop Sidebar */}
      <AssistantSidebar
        threads={threads}
        activeThreadId={activeThreadId}
        onSelectThread={handleSelectThread}
        onCreateThread={handleCreateThread}
        className="hidden lg:flex"
      />

      {/* Mobile Sidebar Overlay */}
      {isMobileSidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setIsMobileSidebarOpen(false)}
          />
          <div className="relative z-50 flex">
            <AssistantSidebar
              threads={threads}
              activeThreadId={activeThreadId}
              onSelectThread={handleSelectThread}
              onCreateThread={handleCreateThread}
              onCloseMobile={() => setIsMobileSidebarOpen(false)}
            />
          </div>
        </div>
      )}

      {/* Main Conversation Workspace */}
      <section className="flex-1 flex flex-col min-w-0 bg-slate-50/40 relative">
        {/* Context Banner */}
        <ContextBanner
          context={context}
          onChangeContext={setContext}
          onToggleSidebar={() => setIsMobileSidebarOpen(true)}
        />

        {/* Error notification if any */}
        {error && (
          <div className="mx-4 mt-2 p-2.5 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-800 flex items-center justify-between">
            <span>⚠️ {error}</span>
          </div>
        )}

        {/* Message History */}
        <ChatMessageList
          messages={messages}
          isStreaming={isStreaming}
          onSelectCitation={handleSelectCitation}
          onSendFeedback={sendFeedback}
          studentId={context.student_id}
        />

        {/* Bottom Input Area */}
        <div className="p-3 sm:p-4 bg-white border-t border-slate-200">
          <SuggestedPrompts
            onSelectPrompt={sendMessage}
            riskScore={context.risk_score}
            disabled={isStreaming}
          />

          <div className="mt-2">
            <ChatComposer
              onSendMessage={sendMessage}
              onStopGeneration={stopGeneration}
              isStreaming={isStreaming}
            />
          </div>
        </div>
      </section>

      {/* Evidence Drawer for interactive Citation Pills */}
      <EvidenceDrawer
        open={isDrawerOpen}
        close={() => setIsDrawerOpen(false)}
        riskFactors={DEFAULT_RISK_FACTORS}
        snapshotId={`snap-${context.student_id}-d27`}
        selectedEvidenceId={selectedEvidenceId}
      />
    </div>
  );
};
