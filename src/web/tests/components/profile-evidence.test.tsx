import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PredictionDetail } from "../../src/components/predictions/PredictionDetail";
import { EvidencePanel } from "../../src/components/predictions/EvidencePanel";
import { EvidenceDrawer } from "../../src/components/evidence/EvidenceDrawer";
import { brief, jsonResponse, prediction, insufficientPrediction } from "../fixtures/learnguard";
import { mockFetch } from "./helpers";

function profileApi(status: "READY" | "INSUFFICIENT_DATA" = "READY") {
  return mockFetch((url) => {
    if (url === "/api/predictions/pred-1") return jsonResponse(status === "READY" ? prediction : insufficientPrediction);
    if (url.endsWith("/brief")) return jsonResponse(brief);
    if (url.endsWith("/case-decisions")) return jsonResponse({ items: [] });
    if (url.endsWith("/interventions")) return jsonResponse({ items: [] });
    throw new Error(`Unexpected request: ${url}`);
  });
}

describe("Student Profile", () => {
  it("C05 hiển thị đúng prediction READY, brief và bằng chứng", async () => {
    const fetchMock = profileApi();
    render(<PredictionDetail predictionId="pred-1" />);
    expect(await screen.findByRole("heading", { name: "100001" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Chat với sinh viên" })).toBeVisible();
    expect(screen.queryByText("Vượt ngưỡng")).not.toBeInTheDocument();
    expect(await screen.findByText("Sinh viên cần được cố vấn xem xét.", { selector: "p" })).toBeVisible();
    expect(screen.getByRole("link", { name: /Quay lại Sinh viên/ })).toHaveAttribute("href", "/students");
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/case-decisions"))).toBe(true);
  });

  it("C06 không render review khi dữ liệu chưa đủ", async () => {
    const fetchMock = profileApi("INSUFFICIENT_DATA");
    render(<PredictionDetail predictionId="pred-1" />);
    expect(await screen.findByText("Chưa đủ dữ liệu để dự báo")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Duyệt brief" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.every(([url]) => !String(url).endsWith("/brief"))).toBe(true);
  });

  it("C07 mở citation tới đúng evidence và Escape trả focus", async () => {
    profileApi();
    render(<PredictionDetail predictionId="pred-1" />);
    const citation = await screen.findByRole("button", { name: "Mở bằng chứng ev-vle-1" });
    const user = userEvent.setup();
    await user.click(citation);
    const dialog = screen.getByRole("dialog", { name: "Chi tiết bằng chứng và nguồn dữ liệu" });
    expect(within(dialog).getByText("Đang chọn")).toBeVisible();
    expect(within(dialog).getByText("Giá trị: 12 lượt click")).toBeVisible();
    expect(within(dialog).getByText("Nguồn: studentVle")).toBeVisible();
    expect(screen.getByRole("button", { name: /Đóng bảng nguồn/ })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(citation).toHaveFocus();
  });

  it("C06 hiển thị lỗi profile 503", async () => {
    mockFetch(() => jsonResponse({ detail: "Dịch vụ gián đoạn" }, 503));
    render(<PredictionDetail predictionId="pred-1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Dịch vụ gián đoạn");
  });
});

describe("Evidence Drawer", () => {
  it("C08 báo citation lạ, không chọn nhầm factor", () => {
    render(<EvidenceDrawer open close={vi.fn()} riskFactors={prediction.risk_factors} selectedEvidenceId="ev-missing" />);
    expect(screen.getByRole("alert")).toHaveTextContent("ev-missing");
    expect(screen.queryByText("Đang chọn")).not.toBeInTheDocument();
  });

  it("C08 báo rõ khi không có factor", () => {
    render(<EvidenceDrawer open close={vi.fn()} riskFactors={[]} />);
    expect(screen.getByText(/Không có yếu tố rủi ro/)).toBeVisible();
  });

  it("C09 giữ Tab trong drawer", async () => {
    render(<EvidenceDrawer open close={vi.fn()} riskFactors={prediction.risk_factors} />);
    const close = screen.getByRole("button", { name: /Đóng bảng nguồn/ });
    expect(close).toHaveFocus();
    await userEvent.keyboard("{Tab}");
    expect(close).toHaveFocus();
  });
});

describe("Student Profile Enhancements", () => {
  it("mở panel chat, gửi tin nhắn, đóng bằng Escape, không hiển thị Đang trực tuyến", async () => {
    profileApi();
    render(<PredictionDetail predictionId="pred-1" />);
    const chatBtn = await screen.findByRole("button", { name: "Chat với sinh viên" });
    const user = userEvent.setup();

    // Ban đầu chưa có chat panel
    expect(screen.queryByRole("complementary", { name: "Trao đổi với sinh viên" })).not.toBeInTheDocument();

    // Mở Chat
    await user.click(chatBtn);
    const panel = await screen.findByRole("complementary", { name: "Trao đổi với sinh viên" });
    expect(panel).toBeVisible();

    // Không có chữ 'Đang trực tuyến'
    expect(within(panel).queryByText("Đang trực tuyến")).not.toBeInTheDocument();

    // Gửi tin nhắn mới
    const input = within(panel).getByPlaceholderText(/Nhập tin nhắn…/);
    await user.type(input, "Em cần hỗ trợ gì không?{Enter}");
    expect(await within(panel).findByText("Em cần hỗ trợ gì không?")).toBeVisible();

    // Đóng bằng Escape
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "Trao đổi với sinh viên" })).not.toBeInTheDocument();
  });

  it("EvidencePanel phân biệt giá trị 0 và null, hiển thị SHAP direction và không có số 01/02", () => {
    const customPred = {
      ...prediction,
      risk_factors: [
        {
          feature: "vle_active_days",
          observed_value: 0,
          shap_value: 0.15,
          evidence_id: "ev-0",
        },
        {
          feature: "assess_cma_avg_score",
          observed_value: null,
          shap_value: -0.08,
          evidence_id: "ev-null",
        },
      ],
    };
    render(<EvidencePanel prediction={customPred} />);

    // Không có số thứ tự 01 hay 02
    expect(screen.queryByText("01")).not.toBeInTheDocument();
    expect(screen.queryByText("02")).not.toBeInTheDocument();

    // Phân biệt 0 thật và null (—)
    expect(screen.getByText("0")).toBeVisible();
    expect(screen.getByText("—")).toBeVisible();

    // SHAP direction
    expect(screen.getByText("Tăng rủi ro")).toBeVisible();
    expect(screen.getByText("Giảm rủi ro")).toBeVisible();
  });

  it("Risk Score hiển thị mô tả ước lượng từ mô hình ML", async () => {
    profileApi();
    render(<PredictionDetail predictionId="pred-1" />);
    expect(await screen.findByText(/Ước lượng xác suất rủi ro từ mô hình ML/)).toBeVisible();
  });
});
