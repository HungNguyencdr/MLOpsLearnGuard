import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAssistantChat } from "@/hooks/useAssistantChat";

function sseResponse(events: string) {
  const bytes = new TextEncoder().encode(events);
  const reader = {
    read: vi.fn().mockResolvedValueOnce({ done: false, value: bytes }).mockResolvedValueOnce({ done: true }),
  };
  return {
    ok: true,
    body: { getReader: () => reader },
  } as unknown as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("useAssistantChat server SSE handling", () => {
  it("continues after a validation error and displays only the server safe fallback", async () => {
    const events = [
      'event: metadata\ndata: {"message_id":"m1","status":"generating"}\n\n',
      'event: error\ndata: {"code":"validation_failed","message":"Đã dùng phản hồi dự phòng."}\n\n',
      'event: token\ndata: {"delta":"Nội dung fallback an toàn."}\n\n',
      'event: citations\ndata: {"citations":[]}\n\n',
      'event: done\ndata: {"message_id":"m1","generation_method":"rule_template","status":"completed","validation_status":"failed_validation"}\n\n',
    ].join("");
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ items: [] }) })
      .mockResolvedValueOnce(sseResponse(events)));

    const { result } = renderHook(() => useAssistantChat("thread-1"));
    await act(async () => {
      await result.current.sendMessage("Phân tích hồ sơ");
    });

    const assistantReply = result.current.messages.find((message) => message.sender === "assistant");
    expect(assistantReply?.content).toBe("Nội dung fallback an toàn.");
    expect(assistantReply?.generation_method).toBe("rule_template");
    expect(assistantReply?.validation_status).toBe("failed_validation");
    expect(result.current.error).toBe("Đã dùng phản hồi dự phòng.");
  });

  it("does not replace a backend/network failure with a mock student analysis", async () => {
    vi.stubGlobal("fetch", vi.fn((_, init?: RequestInit) => {
      if (init?.method === "POST") return Promise.reject(new Error("backend unavailable"));
      return Promise.resolve({ ok: true, json: async () => ({ items: [] }) } as Response);
    }));

    const { result } = renderHook(() => useAssistantChat("thread-1"));
    await act(async () => {
      await result.current.sendMessage("Phân tích hồ sơ");
    });

    const assistantReply = result.current.messages.find((message) => message.sender === "assistant");
    expect(assistantReply?.content).toContain("backend unavailable");
    expect(assistantReply?.content).not.toContain("Dựa trên dữ liệu 28 ngày");
    expect(assistantReply?.generation_method).toBe("rule_template");
    expect(assistantReply?.validation_status).toBe("generation_failed");
  });

  it("sends an idempotency key and reloads persisted messages when switching threads", async () => {
    const postResponse = sseResponse(
      'event: token\ndata: {"delta":"Đã kiểm định."}\n\n' +
      'event: done\ndata: {"message_id":"m2","generation_method":"rule_template","status":"completed","validation_status":"passed_fallback"}\n\n',
    );
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ items: [{
          message_id: "persisted-first",
          sender_role: "assistant",
          content: "Lịch sử đã lưu trước khi tải trang",
          citations: [],
          created_at: "2026-11-25T00:00:00Z",
        }] }),
      })
      .mockResolvedValueOnce(postResponse)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          items: [{
            message_id: "persisted-1",
            sender_role: "assistant",
            content: "Lịch sử của thread hai",
            citations: [],
            created_at: "2026-11-26T00:00:00Z",
          }],
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    const { result, rerender } = renderHook(
      ({ threadId }) => useAssistantChat(threadId),
      { initialProps: { threadId: "thread-1" } },
    );
    await waitFor(() => {
      expect(result.current.messages[0]?.content).toBe("Lịch sử đã lưu trước khi tải trang");
    });
    await act(async () => {
      await result.current.sendMessage("Lượt đầu");
    });
    const postBody = JSON.parse(fetchMock.mock.calls[1][1].body as string);
    expect(postBody.idempotency_key).toEqual(expect.any(String));

    rerender({ threadId: "thread-2" });
    await waitFor(() => {
      expect(result.current.messages[0]?.content).toBe("Lịch sử của thread hai");
    });
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/assistant/threads/thread-2/messages");
  });
});
