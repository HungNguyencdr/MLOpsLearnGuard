"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import {
  AssistantMessage,
  AssistantContext,
  CitationItem,
  FeedbackRating,
} from "@/types/assistant";

export interface UseAssistantChatOptions {
  threadId: string;
  initialContext?: AssistantContext;
  initialMessages?: AssistantMessage[];
  useMock?: boolean;
}

interface PersistedAssistantMessage {
  message_id: string;
  sender_role: "user" | "assistant";
  content?: string;
  citations?: string[];
  generation_method?: "llm" | "rule_template" | null;
  latency_ms?: number | null;
  validation_status?: string | null;
  created_at: string;
}

const DEFAULT_MOCK_RESPONSES: Record<string, { content: string; citations: string[]; citation_items: CitationItem[] }> = {
  default: {
    content: `Dựa trên dữ liệu 28 ngày đầu kỳ học (Mốc cắt: Cutoff Ngày 27):\n\n1. **Tương tác VLE rất thấp:** Sinh viên chỉ đạt 4 lượt click trang chủ [evidence:ev-vle-homepage-01] so với mức trung vị toàn khóa là 85 lượt click. Đây là yếu tố làm tăng rủi ro mạnh nhất (SHAP: +0.312).\n2. **Điểm đánh giá đầu kỳ thấp:** Điểm trung bình các bài kiểm tra đầu kỳ đạt 42.5/100 [evidence:ev-assess-avg-02] (Trung bình khóa: 68.2 điểm).\n\n💡 **Khuyến nghị theo Advisor Guidelines:**\n- Cố vấn nên sớm liên hệ trực tiếp với sinh viên để xác minh khó khăn học tập.\n- Giới thiệu các buổi trợ giảng (tutoring) hoặc tài liệu ôn tập trực tuyến ngay trong tuần này.`,
    citations: ["ev-vle-homepage-01", "ev-assess-avg-02"],
    citation_items: [
      {
        evidence_id: "ev-vle-homepage-01",
        feature: "vle_homepage_clicks",
        observed_value: 4,
        shap_value: 0.312,
        direction: "Tăng rủi ro",
      },
      {
        evidence_id: "ev-assess-avg-02",
        feature: "assess_cma_avg_score",
        observed_value: 42.5,
        shap_value: 0.285,
        direction: "Tăng rủi ro",
      },
    ],
  },
  compare: {
    content: `So sánh hành vi học tập của sinh viên với mặt bằng chung toàn khóa AAA 2013J:\n\n- **Số lượt click VLE:** Sinh viên có 4 lượt [evidence:ev-vle-homepage-01], thấp hơn 95% sinh viên khác trong khóa (Trung vị: 85 lượt).\n- **Điểm kiểm tra:** 42.5 điểm [evidence:ev-assess-avg-02] so với trung bình khóa là 68.2 điểm.\n- **Thời gian đăng ký:** Đăng ký trước ngày khai giảng 14 ngày, không có dấu hiệu bất thường về mặt hành chính.\n\n⚠️ **Nhận định:** Mức độ thụ động trên VLE là tín hiệu cảnh báo quan trọng nhất cần hỗ trợ can thiệp.`,
    citations: ["ev-vle-homepage-01", "ev-assess-avg-02"],
    citation_items: [
      {
        evidence_id: "ev-vle-homepage-01",
        feature: "vle_homepage_clicks",
        observed_value: 4,
        shap_value: 0.312,
        direction: "Tăng rủi ro",
      },
      {
        evidence_id: "ev-assess-avg-02",
        feature: "assess_cma_avg_score",
        observed_value: 42.5,
        shap_value: 0.285,
        direction: "Tăng rủi ro",
      },
    ],
  },
  guidelines: {
    content: `Theo Hướng dẫn Can thiệp Học thuật (Academic Advisor Guidelines) cho trường hợp rủi ro cao:\n\n1. **Giai đoạn tiếp cận (Tuần 5 trở đi):** Tổ chức buổi trao đổi 1-1 trực tiếp hoặc trực tuyến qua email học vụ.\n2. **Xác định nguyên nhân:** Phân biệt khó khăn do kỹ năng công nghệ (VLE) hay do nội dung học phần.\n3. **Hành động cụ thể:**\n   - Hướng dẫn sinh viên truy cập lại tài liệu cơ bản trên VLE [evidence:ev-vle-homepage-01].\n   - Đăng ký lịch ôn tập kèm cặp với trợ giảng bộ môn.\n   - Lên lịch theo dõi định kỳ sau 7 ngày.`,
    citations: ["ev-vle-homepage-01"],
    citation_items: [
      {
        evidence_id: "ev-vle-homepage-01",
        feature: "vle_homepage_clicks",
        observed_value: 4,
        shap_value: 0.312,
        direction: "Tăng rủi ro",
      },
    ],
  },
};

function getMockResponse(promptText: string) {
  const lower = promptText.toLowerCase();
  if (lower.includes("so sánh") || lower.includes("compare") || lower.includes("trung bình")) {
    return DEFAULT_MOCK_RESPONSES.compare;
  }
  if (lower.includes("khuyến nghị") || lower.includes("can thiệp") || lower.includes("guidelines") || lower.includes("hướng dẫn")) {
    return DEFAULT_MOCK_RESPONSES.guidelines;
  }
  return DEFAULT_MOCK_RESPONSES.default;
}

export function useAssistantChat(
  threadId: string,
  initialContext?: AssistantContext,
  initialMessages: AssistantMessage[] = [],
  useMock = false
) {
  const [messages, setMessages] = useState<AssistantMessage[]>(initialMessages);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const activeThreadRef = useRef(threadId);
  const seededMessagesRef = useRef(initialMessages.length > 0);

  useEffect(() => {
    const threadChanged = activeThreadRef.current !== threadId;
    activeThreadRef.current = threadId;
    if (threadChanged) {
      abortControllerRef.current?.abort();
      abortControllerRef.current = null;
      setIsStreaming(false);
      setError(null);
      setMessages([]);
    }
    if (threadId.startsWith("mock-")) return;
    if (!threadChanged && seededMessagesRef.current) return;

    const controller = new AbortController();
    fetch(`/api/v1/assistant/threads/${threadId}/messages`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) return;
        const body = await response.json();
        const persisted: PersistedAssistantMessage[] = Array.isArray(body.items) ? body.items : [];
        const hydrated = persisted.map((item) => ({
            id: item.message_id,
            sender: item.sender_role,
            content: item.content || "",
            citations: item.citations || [],
            generation_method: item.generation_method || undefined,
            latency_ms: item.latency_ms ?? undefined,
            validation_status: item.validation_status ?? undefined,
            created_at: item.created_at,
          }));
        setMessages((previous) => previous.length === 0 ? hydrated : previous);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [threadId]);

  const stopGeneration = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsStreaming(false);
    }
  }, []);

  const simulateMockStream = useCallback(
    async (userPrompt: string, assistantMsgId: string, signal: AbortSignal) => {
      const mockData = getMockResponse(userPrompt);
      const fullText = mockData.content;
      const words = fullText.split(" ");
      let currentContent = "";

      for (let i = 0; i < words.length; i++) {
        if (signal.aborted) {
          break;
        }
        currentContent += (i > 0 ? " " : "") + words[i];

        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMsgId
              ? {
                  ...msg,
                  content: currentContent,
                  citations: mockData.citations,
                  citation_items: mockData.citation_items,
                  generation_method: "mock",
                }
              : msg
          )
        );

        // Small delay between tokens to simulate network stream
        await new Promise((resolve) => setTimeout(resolve, 25));
      }

      if (!signal.aborted) {
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMsgId
              ? {
                  ...msg,
                  content: fullText,
                  citations: mockData.citations,
                  citation_items: mockData.citation_items,
                  generation_method: "mock",
                  latency_ms: 320,
                  validation_status: "passed",
                }
              : msg
          )
        );
      }
      setIsStreaming(false);
    },
    []
  );

  const sendMessage = useCallback(
    async (promptText: string) => {
      if (!promptText.trim() || isStreaming) return;

      setError(null);

      const userMsgId = `user-${Date.now()}`;
      const assistantMsgId = `asst-${Date.now()}`;

      const userMessage: AssistantMessage = {
        id: userMsgId,
        sender: "user",
        content: promptText.trim(),
        created_at: new Date().toISOString(),
      };

      const pendingAssistantMessage: AssistantMessage = {
        id: assistantMsgId,
        sender: "assistant",
        content: "",
        created_at: new Date().toISOString(),
        generation_method: useMock ? "mock" : "llm",
      };

      setMessages((prev) => [...prev, userMessage, pendingAssistantMessage]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortControllerRef.current = controller;

      if (useMock || threadId.startsWith("mock-")) {
        await simulateMockStream(promptText, assistantMsgId, controller.signal);
        return;
      }

      try {
        const response = await fetch(`/api/v1/assistant/threads/${threadId}/messages`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "text/event-stream",
          },
          body: JSON.stringify({
            content: promptText,
            stream: true,
            context: initialContext,
            idempotency_key: globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random()}`,
          }),
          signal: controller.signal,
        });

        if (!response.ok) {
          const errData = await response.json().catch(() => null);
          const errMsg = errData?.detail || errData?.error || `Lỗi kết nối máy chủ (${response.status})`;
          throw new Error(errMsg);
        }

        if (!response.body) {
          throw new Error("Không nhận được dữ liệu phản hồi từ máy chủ");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let accumulatedContent = "";
        let citations: string[] = [];
        let citationItems: CitationItem[] = [];
        let generationMethod: "llm" | "rule_template" | "mock" = "llm";
        let latencyMs: number | undefined;
        let validationStatus: string | undefined;
        let streamErrorCode: string | undefined;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          let currentEvent = "";

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) {
              currentEvent = "";
              continue;
            }

            if (trimmed.startsWith("event:")) {
              currentEvent = trimmed.slice(6).trim();
            } else if (trimmed.startsWith("data:")) {
              const dataStr = trimmed.slice(5).trim();
              try {
                const parsed = JSON.parse(dataStr);

                if (currentEvent === "token" || parsed.delta) {
                  accumulatedContent += parsed.delta || "";
                } else if (currentEvent === "citations" || parsed.citations) {
                  if (Array.isArray(parsed.citations)) {
                    if (parsed.citations.length > 0 && typeof parsed.citations[0] === "object") {
                      citationItems = parsed.citations;
                      citations = parsed.citations.map((c: CitationItem) => c.evidence_id);
                    } else {
                      citations = parsed.citations;
                    }
                  }
                } else if (currentEvent === "done" || parsed.status === "completed") {
                  if (parsed.latency_ms) latencyMs = parsed.latency_ms;
                  if (parsed.generation_method) generationMethod = parsed.generation_method;
                  validationStatus = parsed.validation_status || streamErrorCode || validationStatus;
                } else if (currentEvent === "error") {
                  streamErrorCode = parsed.code || "generation_failed";
                  validationStatus = streamErrorCode;
                  setError(parsed.message || "Lỗi xử lý phản hồi");
                }

                setMessages((prev) =>
                  prev.map((msg) =>
                    msg.id === assistantMsgId
                      ? {
                          ...msg,
                          content: accumulatedContent,
                          citations: citations.length > 0 ? citations : msg.citations,
                          citation_items: citationItems.length > 0 ? citationItems : msg.citation_items,
                          generation_method: generationMethod,
                          latency_ms: latencyMs,
                          validation_status: validationStatus,
                        }
                      : msg
                  )
                );
              } catch (parseErr) {
                if (parseErr instanceof SyntaxError) {
                  // Not JSON, ignore or treat as raw delta
                } else {
                  throw parseErr;
                }
              }
            }
          }
        }

        setIsStreaming(false);
      } catch (err: unknown) {
        if (controller.signal.aborted) {
          setIsStreaming(false);
          return;
        }

        const msg = err instanceof Error ? err.message : "Đã có lỗi xảy ra khi tạo câu trả lời.";
        setError(msg);
        setIsStreaming(false);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? {
                  ...m,
                  content: `⚠️ ${msg}`,
                  generation_method: "rule_template",
                  validation_status: "generation_failed",
                }
              : m
          )
        );
      } finally {
        abortControllerRef.current = null;
      }
    },
    [threadId, initialContext, isStreaming, useMock, simulateMockStream]
  );

  const sendFeedback = useCallback(
    async (messageId: string, rating: FeedbackRating, comment?: string) => {
      try {
        if (!useMock && !threadId.startsWith("mock-")) {
          await fetch(`/api/v1/assistant/messages/${messageId}/feedback`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ rating, comment }),
          });
        }
      } catch {
        // Feedback is best-effort
      }
    },
    [threadId, useMock]
  );

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  return {
    messages,
    isStreaming,
    error,
    sendMessage,
    stopGeneration,
    sendFeedback,
    clearMessages,
    setMessages,
  };
}
