import { describe, expect, it } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BriefCard } from "../../src/components/brief/BriefCard";
import type { AdvisorBrief } from "../../src/lib/types";
import { brief, jsonResponse } from "../fixtures/learnguard";
import { mockFetch } from "./helpers";

describe("Advisor Review", () => {
  it("C10 tạo brief khi 404", async () => {
    let current: AdvisorBrief | null = null;
    const fetchMock = mockFetch((url, method) => {
      if (url.endsWith("/brief") && method === "GET") return current ? jsonResponse(current) : jsonResponse({ detail: "Chưa có brief" }, 404);
      if (url.endsWith("/brief") && method === "POST") {
        current = { ...brief };
        return jsonResponse(current, 201);
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    await userEvent.click(await screen.findByRole("button", { name: /Tạo.*tóm tắt/ }));
    expect(await screen.findByText("Sinh viên cần được cố vấn xem xét.", { selector: "p" })).toBeVisible();
    expect(fetchMock.mock.calls.some(([url, init]) => String(url).endsWith("/brief") && init?.method === "POST")).toBe(true);
  });

  it("C10 gửi edit rồi approve với version mới và hiển thị bản sửa", async () => {
    let current: AdvisorBrief = { ...brief };
    const posts: Array<Record<string, unknown>> = [];
    mockFetch((url, method, body) => {
      if (url.endsWith("/brief") && method === "GET") return jsonResponse(current);
      if (url.endsWith("/reviews") && method === "POST") {
        const payload = body as Record<string, unknown>;
        posts.push(payload);
        current = {
          ...current,
          version: current.version + 1,
          revised_text: payload.decision === "edit" ? String(payload.edited_text) : current.revised_text,
          latest_review: { decision: payload.decision as "edit" | "approve", reason: String(payload.reason) },
        };
        return jsonResponse(current, 201);
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    const user = userEvent.setup();
    await user.clear(await screen.findByRole("textbox", { name: /Nội dung hiệu chỉnh/ }));
    await user.type(screen.getByRole("textbox", { name: /Nội dung hiệu chỉnh/ }), "Bản sửa sau đối chiếu");
    await user.type(screen.getByRole("textbox", { name: /Lý do đánh giá/ }), "Đã kiểm tra bằng chứng");
    await user.click(screen.getByRole("button", { name: "Lưu chỉnh sửa" }));
    expect(await screen.findByText("Bản sửa sau đối chiếu", { selector: "p" })).toBeVisible();
    expect(posts[0]).toMatchObject({ base_version: 1, decision: "edit", edited_text: "Bản sửa sau đối chiếu" });
    await user.type(screen.getByRole("textbox", { name: /Lý do đánh giá/ }), "Đồng ý sau sửa");
    await user.click(screen.getByRole("button", { name: "Duyệt brief" }));
    await waitFor(() => expect(posts).toHaveLength(2));
    expect(posts[1]).toMatchObject({ base_version: 2, decision: "approve", reason: "Đồng ý sau sửa" });
    expect(await screen.findByText(/Đã phê duyệt/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Duyệt brief" })).not.toBeInTheDocument();
  });

  it("C10 từ chối brief và khóa hành động tiếp theo", async () => {
    let current = { ...brief };
    mockFetch((url, method) => {
      if (url.endsWith("/brief") && method === "GET") return jsonResponse(current);
      if (url.endsWith("/reviews") && method === "POST") {
        current = { ...current, version: 2, latest_review: { decision: "reject" as const, reason: "Không đủ bằng chứng" } };
        return jsonResponse(current, 201);
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    const user = userEvent.setup();
    await user.type(await screen.findByRole("textbox", { name: /Lý do đánh giá/ }), "Không đủ bằng chứng");
    await user.click(screen.getByRole("button", { name: "Từ chối" }));
    expect(await screen.findByText(/Đã từ chối/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Từ chối" })).not.toBeInTheDocument();
  });

  it("C11 409 tải lại version và giữ draft", async () => {
    let current: AdvisorBrief = { ...brief };
    let conflict = true;
    mockFetch((url, method) => {
      if (url.endsWith("/brief") && method === "GET") return jsonResponse(current);
      if (url.endsWith("/reviews") && method === "POST" && conflict) {
        conflict = false;
        current = { ...current, version: 2 };
        return jsonResponse({ detail: "Xung đột phiên bản" }, 409);
      }
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    const user = userEvent.setup();
    const edit = await screen.findByRole("textbox", { name: /Nội dung hiệu chỉnh/ });
    await user.clear(edit);
    await user.type(edit, "Bản nháp cần giữ");
    await user.type(screen.getByRole("textbox", { name: /Lý do đánh giá/ }), "Cần xem lại");
    await user.click(screen.getByRole("button", { name: "Lưu chỉnh sửa" }));
    expect(await screen.findByText(/Bản nháp chỉnh sửa của bạn đã được giữ lại/)).toBeVisible();
    expect(edit).toHaveValue("Bản nháp cần giữ");
    expect(screen.getByRole("textbox", { name: /Lý do đánh giá/ })).toHaveValue("Cần xem lại");
  });

  it.each([422, 503])("C11 lỗi %s không báo lưu thành công và giữ input", async (status) => {
    mockFetch((url, method) => {
      if (url.endsWith("/brief") && method === "GET") return jsonResponse(brief);
      if (url.endsWith("/reviews") && method === "POST") return jsonResponse({ detail: `Lỗi lưu ${status}` }, status);
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    const user = userEvent.setup();
    const reason = await screen.findByRole("textbox", { name: /Lý do đánh giá/ });
    await user.type(reason, "Cần kiểm tra");
    await user.click(screen.getByRole("button", { name: "Duyệt brief" }));
    expect(await screen.findByText(`Lỗi lưu ${status}`)).toBeVisible();
    expect(reason).toHaveValue("Cần kiểm tra");
    expect(screen.queryByText("Đã lưu đánh giá của cố vấn thành công.")).not.toBeInTheDocument();
  });

  it("C11 network reject giữ draft và không báo thành công", async () => {
    mockFetch((url, method) => {
      if (url.endsWith("/brief") && method === "GET") return jsonResponse(brief);
      if (url.endsWith("/reviews") && method === "POST") throw new TypeError("Failed to fetch");
      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    render(<BriefCard predictionId="pred-1" />);
    const user = userEvent.setup();
    const edit = await screen.findByRole("textbox", { name: /Nội dung hiệu chỉnh/ });
    await user.clear(edit);
    await user.type(edit, "Bản sửa trước khi mất mạng");
    const reason = screen.getByRole("textbox", { name: /Lý do đánh giá/ });
    await user.type(reason, "Đã xem bằng chứng");
    await user.click(screen.getByRole("button", { name: "Lưu chỉnh sửa" }));
    expect(await screen.findByText(/Failed to fetch/)).toBeVisible();
    expect(edit).toHaveValue("Bản sửa trước khi mất mạng");
    expect(reason).toHaveValue("Đã xem bằng chứng");
    expect(screen.queryByText("Đã lưu đánh giá của cố vấn thành công.")).not.toBeInTheDocument();
  });
});
