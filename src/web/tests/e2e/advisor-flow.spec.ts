import { expect, test } from "@playwright/test";
import { installMockApi } from "./mock-api";

test("P0 Dashboard → Profile → Citation → AI placeholder → Review", async ({ page }) => {
  const api = await installMockApi(page);
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Tổng quan học tập" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
  await page.getByRole("link", { name: "Xem hồ sơ" }).click();
  await expect(page).toHaveURL(/\/students\/pred-1$/);
  await expect(page.getByRole("heading", { name: "100001" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Chat với sinh viên" })).toBeVisible();

  const citation = page.getByRole("button", { name: "Mở bằng chứng ev-vle-1" }).last();
  await citation.click();
  const dialog = page.getByRole("dialog", { name: "Chi tiết bằng chứng và nguồn dữ liệu" });
  await expect(dialog.getByText("Đang chọn")).toBeVisible();
  await expect(dialog.getByText("Giá trị: 12 lượt click")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(citation).toBeFocused();

  await page.getByRole("link", { name: "Trợ lý AI" }).first().click();
  await expect(page.getByRole("heading", { name: "Trợ lý AI chưa khả dụng" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Chat chưa khả dụng" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeDisabled();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "100001" })).toBeVisible();

  await page.getByRole("textbox", { name: /Nội dung hiệu chỉnh/ }).fill("Bản sửa sau đối chiếu");
  await page.getByRole("textbox", { name: /Lý do đánh giá/ }).fill("Đã kiểm tra bằng chứng");
  await page.getByRole("button", { name: "Lưu chỉnh sửa" }).click();
  await expect(page.getByText("Bản sửa sau đối chiếu", { exact: true }).first()).toBeVisible();
  await page.getByRole("textbox", { name: /Lý do đánh giá/ }).fill("Đồng ý sau sửa");
  await page.getByRole("button", { name: "Duyệt brief" }).click();
  await expect(page.getByText("Đã phê duyệt")).toBeVisible();
  expect(api.calls.filter((call) => call.path === "/api/briefs/brief-1/reviews").map((call) => call.body)).toMatchObject([
    { base_version: 1, decision: "edit" },
    { base_version: 2, decision: "approve" },
  ]);
  expect(api.calls.some((call) => call.path.includes("chat"))).toBe(false);
  expect(api.unhandled).toEqual([]);
});

test("E01 Students search/filter/sort/pagination mở đúng profile", async ({ page }) => {
  const api = await installMockApi(page, { paginate: true });
  await page.goto("/students");
  await expect(page.getByRole("link", { name: "Xem hồ sơ" }).first()).toBeVisible();
  await page.getByRole("button", { name: "Sau" }).click();
  await expect(page.getByText(/Trang 2\/2/)).toBeVisible();
  await page.getByRole("button", { name: "Trước" }).click();
  await page.getByRole("textbox", { name: "Tìm mã sinh viên" }).fill("100001");
  await page.getByRole("button", { name: "Tìm" }).click();
  await page.getByRole("combobox", { name: "Lọc trạng thái dự báo" }).selectOption("READY");
  await page.getByRole("combobox", { name: "Sắp xếp danh sách" }).selectOption("id_student_asc");
  await page.getByRole("checkbox", { name: "Chỉ vượt ngưỡng" }).check();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toHaveCount(1);
  expect(api.calls.some((call) => call.path.includes("/predictions") && call.method === "GET")).toBe(true);
  await page.getByRole("link", { name: "Xem hồ sơ" }).click();
  await expect(page).toHaveURL(/\/students\/pred-1$/);
  expect(api.unhandled).toEqual([]);
});

test("E02 tạo brief fallback khi chưa có", async ({ page }) => {
  const api = await installMockApi(page, { noBrief: true });
  await page.goto("/students/pred-1");
  await page.getByRole("button", { name: /Tạo.*tóm tắt/ }).click();
  await expect(page.getByRole("heading", { name: "Bản tóm tắt dành cho cố vấn" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mở bằng chứng ev-vle-1" }).last()).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

for (const status of [409, 503] as const) {
  test(`E03 review ${status} không báo thành công`, async ({ page }) => {
    const api = await installMockApi(page, { reviewFailure: status });
    await page.goto("/students/pred-1");
    const reason = page.getByRole("textbox", { name: /Lý do đánh giá/ });
    await reason.fill("Cần kiểm tra lại");
    await page.getByRole("button", { name: "Duyệt brief" }).click();
    await expect(page.getByText(status === 409 ? /Bản nháp chỉnh sửa/ : "Review error 503")).toBeVisible();
    await expect(reason).toHaveValue("Cần kiểm tra lại");
    await expect(page.getByText("Đã lưu đánh giá của cố vấn thành công.")).toHaveCount(0);
    expect(api.unhandled).toEqual([]);
  });
}

test("E04 cohort API lỗi rồi retry", async ({ page }) => {
  const api = await installMockApi(page, { cohortFailureOnce: true });
  await page.goto("/dashboard");
  await expect(page.getByRole("alert").first()).toContainText("Cohort API unavailable");
  await page.getByRole("alert").getByRole("button", { name: "Thử lại" }).first().click();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

test("E04 summary timeout và retry không hiện số liệu giả", async ({ page }) => {
  const api = await installMockApi(page, { summaryFailureOnce: true });
  await page.goto("/dashboard");
  await expect(page.getByRole("alert").first()).toContainText("Summary timeout");
  await expect(page.getByRole("region", { name: "Số liệu cohort" }).getByText("0", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Thử lại dữ liệu" }).click();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toBeVisible();
  expect(api.unhandled).toEqual([]);
});

for (const viewport of [
  { width: 375, height: 812 },
  { width: 768, height: 1024 },
  { width: 1440, height: 900 },
]) {
  test(`E05 responsive ${viewport.width}×${viewport.height}`, async ({ page }) => {
    const api = await installMockApi(page);
    await page.setViewportSize(viewport);
    await page.goto("/students/pred-1");
    await expect(page.getByRole("heading", { name: "100001" })).toBeVisible();
    await page.getByRole("button", { name: "Mở bảng nguồn dữ liệu chi tiết" }).click();
    const dialog = page.getByRole("dialog", { name: "Chi tiết bằng chứng và nguồn dữ liệu" });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("button", { name: /Đóng bảng nguồn/ })).toBeInViewport();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    const horizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(horizontalOverflow).toBe(false);
    expect(api.unhandled).toEqual([]);
  });
}

test("E03 network reject khi lưu review giữ draft", async ({ page }) => {
  const api = await installMockApi(page, { networkRejectOnReview: true });
  await page.goto("/students/pred-1");
  const reason = page.getByRole("textbox", { name: /Lý do đánh giá/ });
  await reason.fill("Đã kiểm tra kỹ");
  await page.getByRole("button", { name: "Duyệt brief" }).click();
  await expect(reason).toHaveValue("Đã kiểm tra kỹ");
  await expect(page.getByText("Đã lưu đánh giá của cố vấn thành công.")).toHaveCount(0);
  expect(api.unhandled).toEqual([]);
});

test("E06 empty summary hiện thông báo rỗng và ẩn pagination", async ({ page }) => {
  const api = await installMockApi(page, { emptySummary: true });
  await page.goto("/students");
  await expect(page.getByText("Chưa có hồ sơ phù hợp")).toBeVisible();
  await expect(page.getByRole("link", { name: "Xem hồ sơ" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Sau" })).toHaveCount(0);
  expect(api.unhandled).toEqual([]);
});

test("E07 Chat panel in-layout trên desktop và drawer/sheet trên mobile", async ({ page }) => {
  const api = await installMockApi(page);
  await page.goto("/students/pred-1");

  // Desktop (1280x800)
  await page.setViewportSize({ width: 1280, height: 800 });
  const chatBtn = page.getByRole("button", { name: "Chat với sinh viên" });
  await chatBtn.click();

  const chatPanel = page.getByRole("complementary", { name: "Trao đổi với sinh viên" });
  await expect(chatPanel).toBeVisible();
  await expect(page.getByText("Đang trực tuyến")).toHaveCount(0);

  // Gửi tin nhắn
  const chatInput = page.getByPlaceholder(/Nhập tin nhắn…/);
  await chatInput.fill("Thầy/cô muốn trao đổi tiến độ");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Thầy/cô muốn trao đổi tiến độ")).toBeVisible();

  // Đóng bằng nút X
  await page.getByRole("button", { name: "Đóng khung chat" }).click();
  await expect(chatPanel).toBeHidden();

  // Mobile (375x812)
  await page.setViewportSize({ width: 375, height: 812 });
  await chatBtn.click();
  await expect(chatPanel).toBeVisible();
  // Đóng bằng phím Escape
  await page.keyboard.press("Escape");
  await expect(chatPanel).toBeHidden();

  expect(api.unhandled).toEqual([]);
});
