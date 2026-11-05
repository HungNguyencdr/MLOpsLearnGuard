import { describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { OverviewDashboard } from "../../src/components/overview/OverviewDashboard";
import { StudentDirectory } from "../../src/components/students/StudentDirectory";
import { cohort, jsonResponse, prediction, summary, summaryItem } from "../fixtures/learnguard";
import { mockFetch, renderWithCohort } from "./helpers";

describe("Dashboard", () => {
  it("C01 lấy số liệu và hồ sơ ưu tiên từ đúng cohort", async () => {
    const fetchMock = mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) return jsonResponse(summary());
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<OverviewDashboard />);

    expect(await screen.findByRole("link", { name: "Xem hồ sơ" })).toHaveAttribute("href", "/students/pred-1");
    const stats = screen.getByRole("region", { name: "Số liệu cohort" });
    expect(within(stats).getByText("Hồ sơ trong cohort")).toBeVisible();
    expect(within(stats).getByText("3")).toBeVisible();
    expect(within(stats).getByText("Vượt ngưỡng rủi ro")).toBeVisible();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("page_size=5&risk_only=true"))).toBe(true);
  });

  it("C02 tách lỗi API khỏi số liệu thành công và cho thử lại cohort", async () => {
    let calls = 0;
    mockFetch((url) => {
      if (url === "/api/cohorts") {
        calls += 1;
        return calls === 1 ? jsonResponse({ detail: "Máy chủ tạm ngừng" }, 503) : jsonResponse({ items: [cohort] });
      }
      if (url.includes("/predictions?")) return jsonResponse(summary());
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<OverviewDashboard />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Máy chủ tạm ngừng");
    await userEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
    expect(calls).toBe(2);
  });

  it("C02 không hiển thị số 0 giả khi summary lỗi và retry thành công", async () => {
    let calls = 0;
    mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) {
        calls += 1;
        return calls === 1 ? jsonResponse({ detail: "Summary timeout" }, 504) : jsonResponse(summary());
      }
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<OverviewDashboard />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Summary timeout");
    const stats = screen.getByRole("region", { name: "Số liệu cohort" });
    expect(within(stats).queryByText("0")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Thử lại dữ liệu" }));
    expect(await screen.findByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
    expect(calls).toBe(2);
  });
});

describe("Students", () => {
  it("C03 gửi đúng search, filter, sort và phân trang", async () => {
    const requests: URL[] = [];
    mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) {
        const parsed = new URL(url, "http://localhost");
        requests.push(parsed);
        const page = Number(parsed.searchParams.get("page"));
        return jsonResponse({ ...summary([summaryItem(prediction)]), page, total_pages: 2 });
      }
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<StudentDirectory />);
    expect(await screen.findByRole("link", { name: "Xem hồ sơ" })).toHaveAttribute("href", "/students/pred-1");
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: "Tìm mã sinh viên" }), "100001");
    await user.click(screen.getByRole("button", { name: "Tìm" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Lọc trạng thái dự báo" }), "READY");
    await user.click(screen.getByRole("checkbox", { name: "Chỉ vượt ngưỡng" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Sắp xếp danh sách" }), "id_student_asc");
    await waitFor(() => {
      const last = requests.at(-1)!.searchParams;
      expect(last.get("search")).toBe("100001");
      expect(last.get("status")).toBe("READY");
      expect(last.get("risk_only")).toBe("true");
      expect(last.get("sort_by")).toBe("id_student");
      expect(last.get("sort_dir")).toBe("asc");
      expect(last.get("page")).toBe("1");
    });
    await user.click(screen.getByRole("button", { name: "Sau" }));
    await waitFor(() => expect(requests.at(-1)!.searchParams.get("page")).toBe("2"));
  });

  it("C04 hiện lỗi rồi nạp lại, không giữ danh sách cũ", async () => {
    let summaryCalls = 0;
    mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) {
        summaryCalls += 1;
        return summaryCalls === 1 ? jsonResponse({ detail: "Dịch vụ gián đoạn" }, 503) : jsonResponse(summary());
      }
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<StudentDirectory />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Dịch vụ gián đoạn");
    expect(screen.queryByRole("link", { name: "Xem hồ sơ" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(await screen.findByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
  });

  it("C04 danh sách rỗng không hiện hàng giả và ẩn pagination", async () => {
    const urls: string[] = [];
    mockFetch((url) => {
      urls.push(url);
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) return jsonResponse({ ...summary([]), total: 0, total_pages: 1 });
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<StudentDirectory />);
    await waitFor(() => {
      expect(screen.getByText("Chưa có hồ sơ phù hợp")).toBeInTheDocument();
    });
    expect(screen.queryByRole("link", { name: "Xem hồ sơ" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sau" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Trước" })).not.toBeInTheDocument();
  });

  it("C04 network abort giữa chừng hiện lỗi và không crash", async () => {
    mockFetch((url) => {
      if (url === "/api/cohorts") return jsonResponse({ items: [cohort] });
      if (url.includes("/predictions?")) throw new TypeError("Failed to fetch");
      throw new Error(`Unexpected request: ${url}`);
    });
    renderWithCohort(<StudentDirectory />);
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Xem hồ sơ" })).not.toBeInTheDocument();
  });
});
