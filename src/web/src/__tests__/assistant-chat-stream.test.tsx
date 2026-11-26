import { act, renderHook } from "@testing-library/react";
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
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(sseResponse(events)));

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
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("backend unavailable")));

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
});
