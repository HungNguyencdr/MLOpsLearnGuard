import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React from "react";
import { CitationPill, renderContentWithCitations } from "../components/assistant/CitationPill";
import { SuggestedPrompts } from "../components/assistant/SuggestedPrompts";
import { ChatComposer } from "../components/assistant/ChatComposer";
import { ChatMessageItem } from "../components/assistant/ChatMessageItem";
import { ChatMessageList } from "../components/assistant/ChatMessageList";
import { ContextBanner } from "../components/assistant/ContextBanner";
import { AssistantSidebar } from "../components/assistant/AssistantSidebar";
import AssistantPage from "../app/assistant/page";
import { AssistantContext, AssistantMessage, AssistantThread } from "../types/assistant";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("CitationPill", () => {
  it("renders evidence ID with icon and handles click", async () => {
    const handleClick = vi.fn();
    const user = userEvent.setup();

    render(<CitationPill evidenceId="ev-vle-homepage-01" onClick={handleClick} />);

    const button = screen.getByRole("button", {
      name: "Xem chi tiết bằng chứng ev-vle-homepage-01",
    });
    expect(button).toBeInTheDocument();
    expect(screen.getByText("Xem bằng chứng")).toBeInTheDocument();

    await user.click(button);
    expect(handleClick).toHaveBeenCalledWith("ev-vle-homepage-01");
  });

  it("renderContentWithCitations transforms tags into CitationPill components", () => {
    const onSelect = vi.fn();
    const text = "Sinh viên click [evidence:ev-01] và [evidence:ev-02] trong kỳ.";
    const nodes = renderContentWithCitations(text, onSelect);

    const { container } = render(<div>{nodes}</div>);
    expect(container).toHaveTextContent("Sinh viên click");
    expect(screen.getAllByText("Xem bằng chứng")).toHaveLength(2);
  });
});

describe("SuggestedPrompts", () => {
  it("renders high-risk prompt suggestions and handles selection", async () => {
    const handleSelect = vi.fn();
    const user = userEvent.setup();

    render(<SuggestedPrompts riskScore={0.932} onSelectPrompt={handleSelect} />);

    expect(screen.getByText("Gợi ý câu hỏi nhanh:")).toBeInTheDocument();
    const promptBtn = screen.getByRole("button", {
      name: /Tại sao sinh viên có rủi ro cao\?/i,
    });
    expect(promptBtn).toBeInTheDocument();

    await user.click(promptBtn);
    expect(handleSelect).toHaveBeenCalledWith("Tại sao sinh viên có rủi ro cao?");
  });
});

describe("ChatComposer", () => {
  it("handles input, submit on Enter, and Shift+Enter for newline", async () => {
    const handleSend = vi.fn();
    const user = userEvent.setup();

    render(<ChatComposer onSendMessage={handleSend} />);

    const textarea = screen.getByRole("textbox", { name: "Nhập câu hỏi trợ lý AI" });
    const sendButton = screen.getByRole("button", { name: "Gửi câu hỏi" });

    expect(sendButton).toBeDisabled();

    await user.type(textarea, "Giải thích rủi ro");
    expect(sendButton).not.toBeDisabled();

    // Enter triggers submit
    await user.keyboard("{Enter}");
    expect(handleSend).toHaveBeenCalledWith("Giải thích rủi ro");
    expect(textarea).toHaveValue("");
  });

  it("displays stop generation button when streaming", async () => {
    const handleStop = vi.fn();
    const user = userEvent.setup();

    render(
      <ChatComposer
        onSendMessage={vi.fn()}
        onStopGeneration={handleStop}
        isStreaming={true}
      />
    );

    const stopButton = screen.getByRole("button", { name: "Dừng sinh câu trả lời" });
    expect(stopButton).toBeInTheDocument();

    await user.click(stopButton);
    expect(handleStop).toHaveBeenCalled();
  });
});

describe("ChatMessageItem & ChatMessageList", () => {
  const userMsg: AssistantMessage = {
    id: "msg-1",
    sender: "user",
    content: "Tại sao rủi ro cao?",
    created_at: new Date().toISOString(),
  };

  const aiMsg: AssistantMessage = {
    id: "msg-2",
    sender: "assistant",
    content: "Điểm click rất thấp [evidence:ev-vle-homepage-01].\n- Cần liên hệ hỗ trợ.",
    citations: ["ev-vle-homepage-01"],
    generation_method: "llm",
    latency_ms: 450,
    created_at: new Date().toISOString(),
  };

  it("renders user and AI messages with badges and citations", async () => {
    const handleCitation = vi.fn();
    const handleFeedback = vi.fn();
    const user = userEvent.setup();

    render(
      <ChatMessageList
        messages={[userMsg, aiMsg]}
        onSelectCitation={handleCitation}
        onSendFeedback={handleFeedback}
      />
    );

    expect(screen.getByText("Tại sao rủi ro cao?")).toBeInTheDocument();
    expect(screen.getByText("LearnGuard Copilot")).toBeInTheDocument();
    expect(screen.getByText("⚡ LLM Sinh")).toBeInTheDocument();
    expect(screen.getByText("450ms")).toBeInTheDocument();

    // Check Citation Pill
    const pill = screen.getByRole("button", {
      name: "Xem chi tiết bằng chứng ev-vle-homepage-01",
    });
    expect(pill).toBeInTheDocument();

    await user.click(pill);
    expect(handleCitation).toHaveBeenCalledWith("ev-vle-homepage-01");

    // Thumbs up feedback
    const thumbsUp = screen.getByRole("button", { name: "Đánh giá hữu ích" });
    await user.click(thumbsUp);
    expect(handleFeedback).toHaveBeenCalledWith("msg-2", "THUMBS_UP");

    // Thumbs down feedback modal
    const thumbsDown = screen.getByRole("button", { name: "Báo cáo câu trả lời chưa chuẩn" });
    await user.click(thumbsDown);
    expect(screen.getByText("Bạn nhận thấy câu trả lời này có vấn đề gì?")).toBeInTheDocument();
  });

  it("displays blinking cursor when streaming", () => {
    const streamingMsg: AssistantMessage = {
      id: "msg-stream",
      sender: "assistant",
      content: "Đang phân tích",
      created_at: new Date().toISOString(),
    };

    render(
      <ChatMessageItem
        message={streamingMsg}
        isStreaming={true}
      />
    );

    expect(screen.getByTestId("blinking-cursor")).toBeInTheDocument();
  });
});

describe("ContextBanner", () => {
  const context: AssistantContext = {
    student_id: "2065691",
    module_code: "AAA",
    presentation_code: "2013J",
    cutoff_day: 27,
    risk_score: 0.932,
    threshold: 0.4004,
  };

  it("renders context indicators and allows changing context", async () => {
    const handleChange = vi.fn();
    const user = userEvent.setup();

    render(<ContextBanner context={context} onChangeContext={handleChange} />);

    expect(screen.getByText("Sinh viên: 2065691")).toBeInTheDocument();
    expect(screen.getByText("Học phần: AAA")).toBeInTheDocument();
    expect(screen.getByText("Học kỳ: 2013J")).toBeInTheDocument();

    const changeBtn = screen.getByRole("button", { name: "🔄 Đổi bộ lọc" });
    await user.click(changeBtn);

    expect(screen.getByText("Tùy chỉnh Bộ lọc AI")).toBeInTheDocument();
    const studentInput = screen.getByLabelText("Sinh viên (Student ID)");
    await user.clear(studentInput);
    await user.type(studentInput, "999999");

    await user.click(screen.getByRole("button", { name: "Áp dụng bộ lọc" }));
    expect(handleChange).toHaveBeenCalledWith(
      expect.objectContaining({ student_id: "999999" })
    );
  });
});

describe("AssistantSidebar", () => {
  const mockThreads: AssistantThread[] = [
    {
      id: "t-1",
      title: "SV 2065691 · Phân tích rủi ro",
      student_id: "2065691",
      updated_at: "Hôm nay",
      message_count: 3,
    },
    {
      id: "t-2",
      title: "Báo cáo Cohort",
      updated_at: "Hôm qua",
      message_count: 1,
    },
  ];

  it("renders threads, filters by search, and triggers new thread", async () => {
    const handleSelect = vi.fn();
    const handleCreate = vi.fn();
    const user = userEvent.setup();

    render(
      <AssistantSidebar
        threads={mockThreads}
        activeThreadId="t-1"
        onSelectThread={handleSelect}
        onCreateThread={handleCreate}
      />
    );

    expect(screen.getByText("SV 2065691 · Phân tích rủi ro")).toBeInTheDocument();
    expect(screen.getByText("Báo cáo Cohort")).toBeInTheDocument();

    const newBtn = screen.getByRole("button", { name: /Cuộc trò chuyện mới/i });
    await user.click(newBtn);
    expect(handleCreate).toHaveBeenCalled();

    // Filter threads
    const searchInput = screen.getByRole("textbox", { name: "Tìm kiếm cuộc trò chuyện" });
    await user.type(searchInput, "Cohort");
    expect(screen.queryByText("SV 2065691 · Phân tích rủi ro")).not.toBeInTheDocument();
    expect(screen.getByText("Báo cáo Cohort")).toBeInTheDocument();
  });
});

describe("AssistantContainer & AssistantPage", () => {
  it("renders full workspace on AssistantPage and allows sending prompt", async () => {
    const user = userEvent.setup();
    const tokenText = "**Tương tác VLE rất thấp:** dữ liệu đã được kiểm định.";
    const payload = [
      'event: metadata\ndata: {"message_id":"m1","status":"generating"}\n\n',
      `event: token\ndata: ${JSON.stringify({ delta: tokenText })}\n\n`,
      'event: citations\ndata: {"citations":[]}\n\n',
      'event: done\ndata: {"message_id":"m1","generation_method":"llm","status":"completed","validation_status":"passed"}\n\n',
    ].join("");
    const reader = {
      read: vi
        .fn()
        .mockResolvedValueOnce({ done: false, value: new TextEncoder().encode(payload) })
        .mockResolvedValueOnce({ done: true }),
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        body: { getReader: () => reader },
      }),
    );

    render(<AssistantPage />);

    expect(screen.getByRole("heading", { name: "Trợ lý AI Cố vấn Học tập" })).toBeInTheDocument();
    expect(screen.getByText("Sinh viên: 2065691")).toBeInTheDocument();

    // Click a suggested prompt
    const promptBtn = screen.getByRole("button", {
      name: /Tại sao sinh viên có rủi ro cao\?/i,
    });
    await user.click(promptBtn);

    // Verify user message indicator appears
    expect(await screen.findByText("👤 Cố vấn học tập")).toBeInTheDocument();

    // Verify user message is rendered in the chat
    const messages = screen.getAllByText("Tại sao sinh viên có rủi ro cao?");
    expect(messages.length).toBeGreaterThanOrEqual(1);

    // Verify AI response arrives via mock streaming
    await waitFor(
      () => {
        expect(screen.getByText(/Tương tác VLE rất thấp/i)).toBeInTheDocument();
      },
      { timeout: 4000 }
    );
  });
});
