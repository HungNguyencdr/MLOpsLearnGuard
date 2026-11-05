import { describe, expect, it } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CohortProvider } from "../../src/context/CohortContext";
import { CohortSelector } from "../../src/components/CohortSelector";
import { CaseWorkflow } from "../../src/components/cases/CaseWorkflow";
import { AssistantPlaceholder } from "../../src/components/assistant/AssistantPlaceholder";
import type { CaseDecision, Intervention } from "../../src/lib/types";
import { caseDecision, cohort, intervention, jsonResponse } from "../fixtures/learnguard";
import { mockFetch } from "./helpers";

describe("Cohort context", () => {
  it("C14 chọn cohort đã lưu hợp lệ, fallback khi ID cũ", async () => {
    const other = { ...cohort, cohort_id: "BBB|2014B", code_module: "BBB", code_presentation: "2014B" };
    window.localStorage.setItem("learnguard_cohort", other.cohort_id);
    mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort, other] });
      throw new Error(`Unexpected request: ${url}`);
    });
    const { unmount } = render(<CohortProvider><CohortSelector /></CohortProvider>);
    expect(await screen.findByRole("combobox", { name: "Chọn học phần" })).toHaveValue("BBB");
    unmount();
    window.localStorage.setItem("learnguard_cohort", "OLD|2000A");
    render(<CohortProvider><CohortSelector /></CohortProvider>);
    expect(await screen.findByRole("combobox", { name: "Chọn học phần" })).toHaveValue("AAA");
  });

  it("C14 hiển thị lỗi 503 và retry", async () => {
    let count = 0;
    mockFetch((url) => {
      if (url !== "/api/cohorts") throw new Error(`Unexpected request: ${url}`);
      count += 1;
      return count === 1 ? jsonResponse({ detail: "Không có cohort" }, 503) : jsonResponse({ items: [cohort] });
    });
    render(<CohortProvider><CohortSelector /></CohortProvider>);
    expect(await screen.findByText("Lỗi kết nối")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: /Thử lại/ }));
    expect(await screen.findByRole("combobox", { name: "Chọn học phần" })).toHaveValue("AAA");
  });
});

describe("Case and follow-up", () => {
  it("C12 lưu quyết định, can thiệp và follow-up đúng ID", async () => {
    let decisions: CaseDecision[] = [];
    let actions: Intervention[] = [];
    const posts: Array<{ url: string; body: unknown }> = [];
    mockFetch((url, method, body) => {
      if (method === "GET" && url.endsWith("/case-decisions")) return jsonResponse({ items: decisions });
      if (method === "GET" && url.endsWith("/interventions")) return jsonResponse({ items: actions });
      if (method === "POST") {
        posts.push({ url, body });
        if (url.endsWith("/case-decisions")) {
          decisions = [caseDecision];
          return jsonResponse(caseDecision, 201);
        }
        if (url.endsWith("/interventions")) {
          actions = [intervention];
          return jsonResponse(intervention, 201);
        }
        if (url.endsWith("/follow-ups")) {
          actions = [{ ...intervention, follow_ups: [{ follow_up_id: "follow-1", intervention_id: intervention.intervention_id, note: "Đã gặp", created_at: "2026-11-05T00:00:00Z" }] }];
          return jsonResponse(actions[0].follow_ups![0], 201);
        }
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<CaseWorkflow predictionId="pred-1" />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Can thiệp.*Lập hành động/ }));
    await user.type(screen.getByRole("textbox", { name: "Lý do *" }), "Cần hỗ trợ học tập");
    await user.type(screen.getByRole("textbox", { name: "Người phụ trách *" }), "advisor-1");
    await user.click(screen.getByRole("checkbox", { name: "Tôi xác nhận quyết định này" }));
    await user.click(screen.getByRole("button", { name: "Lưu quyết định" }));
    await waitFor(() => expect(posts[0].body).toMatchObject({ disposition: "intervene", action_owner: "advisor-1" }));
    await user.type(await screen.findByRole("textbox", { name: "Hành động hỗ trợ" }), "Hẹn gặp sinh viên");
    await user.type(screen.getByRole("textbox", { name: "Người thực hiện" }), "advisor-1");
    await user.click(screen.getByRole("button", { name: "Tạo can thiệp" }));
    await user.type(await screen.findByRole("textbox", { name: "Ghi chú theo dõi cho Hẹn gặp sinh viên" }), "Đã gặp");
    await user.click(screen.getByRole("button", { name: "Lưu follow-up" }));
    await waitFor(() => expect(posts[2]).toMatchObject({ url: "/api/interventions/intervention-1/follow-ups", body: { note: "Đã gặp" } }));
  });

  it("C12 lỗi POST giữ lý do và không báo lưu thành công", async () => {
    mockFetch((url, method) => {
      if (method === "GET") return jsonResponse({ items: [] });
      if (url.endsWith("/case-decisions")) return jsonResponse({ detail: "Lưu thất bại" }, 503);
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<CaseWorkflow predictionId="pred-1" />);
    const user = userEvent.setup();
    const reason = screen.getByRole("textbox", { name: "Lý do *" });
    await user.type(reason, "Cần xem lại");
    await user.click(screen.getByRole("checkbox", { name: "Tôi xác nhận quyết định này" }));
    await user.click(screen.getByRole("button", { name: "Lưu quyết định" }));
    expect(await screen.findByText("Lưu thất bại")).toBeVisible();
    expect(reason).toHaveValue("Cần xem lại");
    expect(screen.queryByText("Đã lưu quyết định của cố vấn.")).not.toBeInTheDocument();
  });
});

describe("AI Chat", () => {
  it("C13 chỉ hiển thị placeholder disabled và không phát request", () => {
    const fetchMock = mockFetch(() => { throw new Error("Chat request không được phép"); });
    render(<AssistantPlaceholder />);
    expect(screen.getByRole("heading", { name: "Trợ lý AI chưa khả dụng" })).toBeVisible();
    expect(screen.getByRole("textbox", { name: "Chat chưa khả dụng" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Gửi câu hỏi" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
